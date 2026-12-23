"""What a task's records answer beside its outcome: when each first thing came and what it had cost, what its verdict runs were
refused for and where in the execution that arose, how far each registered limit was used, and how the final stage ended.

* :func:`milestones`: time and tokens from the task's opening to its first program file, check, practice run, verdict run and
  accepted verdict run. The tokens are the usage of every answer the Actor's transcripts hold up to that moment.
* :func:`verdicts`: each verdict run in exactly one of :data:`VERDICTS`, and which principle decided. A program that met the goal
  and was refused on quality is another finding than one that did not meet it.
* :func:`attributed`: for a refused run, which effect on which thing, in which step of the planner and which call
  (:mod:`friday_one.quality_attribution`). **Host-only**: it holds measures and references no role is told.
* :func:`reach`: per role and stage, what was used of each registered limit, the limit as registered and, where the Host's record
  shows it, the limit as applied; which limits were reached; and the word the stage itself ended with.
* :func:`finals`: the tasks by how their final evaluation ended. Only an evaluated task has a success; an unresolved one has none,
  which is not a success of zero.

A record that lacks something is told as :data:`NOT_ON_RECORD`, never as a zero. Files are only read.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from .accounting import Measure, RunClass, Tally, run_class

NOT_ON_RECORD = "not_on_record"
MILESTONES = ("first_file", "first_check", "first_passed_check", "first_practice", "first_verdict", "first_accepted")
VERDICTS = ("goal_and_quality_met", "goal_met_refused_on_quality", "goal_met_quality_undetermined", "goal_failed", "goal_undetermined", "invalid")
EVALUATED = "evaluated"
UNRESOLVED = "unresolved"


def lines_of(path: Path) -> list[dict[str, Any]]:
    told = []
    try:
        with open(path, encoding="utf-8") as stream:
            for line in stream:
                try:
                    item = json.loads(line)
                except ValueError:  # the line being written
                    continue
                if isinstance(item, dict):
                    told.append(item)
    except OSError:
        pass
    return told


def json_of(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _stamp(value: Any) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


# ------------------------------------------------------------------------------------------------ answers and calls of a role
def answers(directory: Path | str, k: int, role: str) -> list[dict[str, Any]]:
    """Every answer of the role's kept transcripts once (by the message's id, which a resumed session copies), in order of time."""
    held: dict[str, dict[str, Any]] = {}
    for path in sorted((Path(directory) / "tasks" / f"T{k}" / role / "host" / "transcripts").glob("*.jsonl")):
        for row in lines_of(path):
            message = row.get("message") if isinstance(row.get("message"), Mapping) else {}
            usage, at = message.get("usage"), _stamp(row.get("timestamp"))
            if row.get("type") != "assistant" or not isinstance(usage, Mapping) or at is None or not message.get("id"):
                continue
            count = {key: int(usage.get(key) or 0) for key in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")}
            budget = count["input_tokens"] + count["cache_creation_input_tokens"] + count["output_tokens"]
            held[str(message["id"])] = {"time": at, "budget_tokens": budget, "full_tokens": budget + count["cache_read_input_tokens"]}  # the last line of an answer has its whole usage
    return sorted(held.values(), key=lambda one: one["time"])


def calls(directory: Path | str, k: int, role: str) -> list[dict[str, Any]]:
    return [row for row in lines_of(Path(directory) / "tasks" / f"T{k}" / role / "tools.jsonl") if row.get("op") == "call" and row.get("tool")]


def stage_of(sid: str) -> str:
    """The stage in the name of a run's or a turn's step (``run:<role>:<stage>:<n>``)."""
    part = str(sid).split(":")
    return part[2] if len(part) > 2 and part[0] in ("run", "turn") else part[1] if len(part) > 1 else str(sid)


# ------------------------------------------------------------------------------------------------ the first of each thing
def check_rows(state: Mapping[str, Any] | None) -> list[Mapping[str, Any]] | None:
    """The Actor's single checks of every stage (``check_log``, whose rows name their stage: each ``check``, and each refused ``practice`` or ``submit``). None where the record has fewer: 1.0 kept none,
    and a log whose rows name no stage, or that is empty beside checks that were counted, is of the stage last open."""
    log = (state or {}).get("check_log")
    if not isinstance(log, list) or not all("stage" in row for row in log):
        return None
    counted = sum(int(count or 0) for one in (*((state or {}).get("earlier") or ()), state or {}) for count in (one.get("checks") or {}).values())
    return log if log or not counted else None


def _first_passed(state: Mapping[str, Any] | None, checks: Sequence[Mapping[str, Any]]) -> float | str | None:
    """When the first check passed: the end of the call the log's first row without a refusal was made in. A record of 1.0 counts passed and
    refused checks by stage and does not say which was which: known only where none of the first stage's was refused."""
    if not checks:
        return None
    rows = check_rows(state)
    if rows:
        made = next((float(row["time"]) for row in rows if row.get("tool") == "check" and not row.get("refusals") and row.get("time") is not None), None)
        return None if made is None else next((float(one["ended"]) for one in checks if float(one["ended"]) >= made), made)
    stages = [*((state or {}).get("earlier") or ()), state or {}]
    first = next((one for one in stages if one.get("stage") == "develop"), {})
    counted = first.get("checks") if isinstance(first.get("checks"), Mapping) else {}
    if counted.get("passed") and counted.get("refused") == 0:
        return float(checks[0]["ended"])
    return NOT_ON_RECORD


def milestones(directory: Path | str, k: int, begin: float, runs: Sequence[Mapping[str, Any]], *, first_file: float | None) -> dict[str, Any]:
    """``runs``: the task's runs in order, each with ``class``, ``outputs`` and the ``time`` it ended; ``first_file``: when a program file was first
    written. A thing that has not come is None; one the record cannot date is :data:`NOT_ON_RECORD`: the transcripts of a conversation are kept when its
    turn ends, so while the first turn is open neither a file nor any use of tokens can be told."""
    checks = sorted((row for row in calls(directory, k, "actor") if row["tool"] == "check" and _stamp(row.get("ended")) is not None), key=lambda row: float(row["ended"]))
    state = json_of(Path(directory) / "tasks" / f"T{k}" / "actor" / "host" / "actor" / "state.json")

    def run(name: str, wanted: Any = lambda outputs: True) -> float | None:
        return next((float(one["time"]) for one in runs if one["class"] == name and wanted(one["outputs"])), None)

    at = {"first_file": first_file, "first_check": float(checks[0]["ended"]) if checks else None, "first_passed_check": _first_passed(state if isinstance(state, Mapping) else None, checks),
          "first_practice": run("practice"), "first_verdict": run("verdict"), "first_accepted": run("verdict", lambda outputs: outputs.get("judgement") == "frozen")}
    said = answers(directory, k, "actor")
    if first_file is None and not said:
        at["first_file"] = NOT_ON_RECORD
    told: dict[str, Any] = {}
    for name in MILESTONES:
        when = at[name]
        if not isinstance(when, float):
            told[name] = when
            continue
        before = [one for one in said if one["time"] <= when]
        told[name] = {"s": when - begin, **{key: sum(one[key] for one in before) if said else NOT_ON_RECORD for key in ("budget_tokens", "full_tokens")}, "answers": len(before) if said else NOT_ON_RECORD}
    return told


# ------------------------------------------------------------------------------------------------ the verdict runs
def verdict_of(outputs: Mapping[str, Any]) -> tuple[str, list[str]]:
    """The one class of a verdict run, and the principles that were not met (or not decided, where nothing else refused it)."""
    if run_class(outputs, Measure.COMPLETION) is RunClass.INVALID:
        return "invalid", []
    goal = run_class(outputs, Measure.COMPLETION)
    answers_ = {str(name): run_class(outputs, name) for name in (Measure.PRINCIPLE_1, Measure.PRINCIPLE_2)}
    failed, open_ = ([name for name, answer in answers_.items() if answer is wanted] for wanted in (RunClass.NOT_MET, RunClass.UNDETERMINED))
    if goal is RunClass.NOT_MET:
        return "goal_failed", failed
    if goal is RunClass.UNDETERMINED:
        return "goal_undetermined", failed or open_
    return ("goal_met_refused_on_quality", failed) if failed else ("goal_met_quality_undetermined", open_) if open_ else ("goal_and_quality_met", [])


def verdicts(runs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The verdict runs of a task: how many of each class, and one row for each with the principles that decided."""
    rows = []
    for run in runs:
        if run["class"] == "verdict":
            kind, decided = verdict_of(run["outputs"])
            rows.append({"run": run["name"], "class": kind, "decided_by": decided, "judgement": run["outputs"].get("judgement")})
    count = Counter(row["class"] for row in rows)
    return {"runs": len(rows), **{name: count.get(name, 0) for name in VERDICTS}, "rows": rows}


def verdicts_of_all(tasks: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """The division over all tasks. ``goal_met`` is of the valid runs and holds the accepted, the refused and the undecided."""
    told = {name: sum(one[name] for one in tasks.values()) for name in ("runs", *VERDICTS)}
    refused = Counter(" and ".join(row["decided_by"]) for one in tasks.values() for row in one["rows"] if row["class"] == "goal_met_refused_on_quality")
    return {**told, "valid": told["runs"] - told["invalid"], "goal_met": sum(told[name] for name in VERDICTS[:3]), "refused_on_quality_by": dict(refused),
            "tasks_that_ended_without_an_accepted_program_though_a_run_met_the_goal": sorted(
                T for T, one in tasks.items() if one.get("resolved") is False and any(one[name] for name in VERDICTS[:3]))}


def attributed(directory: Path | str, run: str) -> dict[str, Any]:
    """HOST-ONLY. The findings that decided a refused run, each with the planner's steps and the calls that share a control step with it."""
    from friday_one import quality_attribution

    root = Path(directory) / "run-root"
    try:
        found = quality_attribution.attribute_stored(root / "host_only" / run)
    except Exception as error:  # noqa: BLE001 - a run that cannot be read is named, and the others are told
        return {"run": run, "findings": NOT_ON_RECORD, "why": f"{type(error).__name__}: {str(error)[:200]}"}
    record = lines_of(root / "public" / run / "record.jsonl")
    steps, moves = quality_attribution.planner_steps(record), quality_attribution.action_calls(record)
    rows = []
    for row in found:
        rows.append({**{key: row.get(key) for key in ("principle", "effect", "thing", "steps", "measure", "reference", "robust")}, "read_at_the_end": bool(row.get("read_at_the_end")),
                     "planner_steps": [{key: steps[n][key] for key in ("index", "skill", "judgement")} for n in quality_attribution.executed_in(row["steps"], steps)],
                     "calls": [{key: moves[n][key] for key in ("call_index", "action")} for n in quality_attribution.executed_in(row["steps"], moves)]})
    return {"run": run, "findings": rows, "why": None}


# ------------------------------------------------------------------------------------------------ how far the limits were used
def _one(used: Any, registered: Any, **more: Any) -> dict[str, Any]:
    number = isinstance(used, (int, float)) and isinstance(registered, (int, float))
    return {"used": used, "registered": registered, "share": used / registered if number and registered else None, "reached": bool(number and used >= registered), **more}


def _tokens(events: Sequence[Mapping[str, Any]], role: str, stage: str, turns: int, open_: int) -> int | str:
    """The budget tokens the Host held against the stage: turns that ended, attempts that were cut, turns held (an event of a kind a record lacks adds
    nothing). What an open turn uses is in no record until it ends: a stage of open turns only has no figure."""
    if open_ and open_ == turns:
        return NOT_ON_RECORD
    done = sum(int((event.get("outputs") or {}).get("budget_tokens") or 0) for event in events if event.get("kind") == "step_done" and str(event.get("step")).startswith(f"turn:{role}:{stage}:"))
    return done + sum(int(event.get("budget_tokens") or 0) for event in events if event.get("kind") in ("turn_charged", "turn_held") and event.get("role") == role and event.get("stage") == stage)


def _observations(rows: Sequence[Mapping[str, Any]], spans: Sequence[tuple[float, float]]) -> tuple[int, Any]:
    """The observation queries charged in the stage's turns, and the limit the Host applied to them: its counter's limit less what earlier stages had spent."""
    spent, before, limit = 0, None, None
    for row in rows:
        at = _stamp(row.get("started"))
        if at is None or not any(a - 1.0 <= at <= b + 1.0 for a, b in spans):
            continue
        charge = int((row.get("charged") or {}).get("observation") or 0)
        spent += charge
        counter = (((row.get("state_after") or {}).get("budgets") or {}).get("observation") or {}) if isinstance(row.get("state_after"), Mapping) else {}
        if counter.get("limit") is not None:
            before = int(counter.get("spent") or 0) - charge if before is None else before
            limit = int(counter["limit"])
    return spent, NOT_ON_RECORD if limit is None else limit - int(before or 0)


def _spans(events: Sequence[Mapping[str, Any]], role: str, stage: str) -> list[tuple[float, float]]:
    begun: dict[str, float] = {}
    told = []
    for event in events:
        sid = str(event.get("step") or "")
        if sid.startswith(f"turn:{role}:{stage}:"):
            if event.get("kind") == "step_started":
                begun.setdefault(sid, float(event["time"]))
            elif event.get("kind") == "step_done" and sid in begun:
                told.append((begun.pop(sid), float(event["time"])))
    return told + [(at, float("inf")) for at in begun.values()]


def reach(directory: Path | str, k: int, raw: Mapping[str, Any], events: Sequence[Mapping[str, Any]], runs: Sequence[Mapping[str, Any]], *,
          own_usage: Mapping[str, Mapping[str, int]] | None = None) -> dict[str, Any]:
    """Per role the turns, and per stage each registered limit: used, registered, applied where the record shows another, reached. A stage has ``ended_by``
    (its own word), ``turns_ended`` (how its turns did) and ``limits_reached``. The tokens are those the Host charged, which is what it held against the limit;
    ``own_usage`` (by role and stage) is what the processes used, where an early ledger charged a resumed session's earlier processes again."""
    budgets, quotas = raw.get("budgets") or {}, raw.get("quotas") or {}
    if not budgets or not quotas:
        return {"told": NOT_ON_RECORD, "why": "the registration names no budgets"}
    first, challenge, per_stage = budgets.get("first") or {}, budgets.get("challenge") or {}, budgets.get("stage_tokens") or {}
    done = {str(event["step"]): dict(event.get("outputs") or {}) for event in events if event.get("kind") == "step_done" and event.get("step")}
    turns = [str(event["step"]) for event in events if event.get("kind") == "step_started" and str(event.get("step") or "").startswith("turn:")]
    back = Counter(str(event.get("role")) for event in events if event.get("kind") in ("turn_held", "turn_refused"))
    told: dict[str, Any] = {}
    for role in ("actor", "proposer", "curator"):
        mine = [sid for sid in turns if sid.split(":")[1] == role]
        if not mine:
            continue
        rows, stages = calls(directory, k, role), {}
        for stage in dict.fromkeys(stage_of(sid) for sid in mine):
            spans, limits = _spans(events, role, stage), {}
            if role == "actor":
                own = [run for run in runs if str(run["sid"]).startswith(f"run:actor:{stage}:")]
                practice = [run["outputs"].get("charged") or {} for run in own if not run["outputs"].get("formal")]
                develop = stage == "develop"
                revised = sum(run["outputs"].get("judgement") == "revise" for run in own) if develop else 0
                base, more = quotas.get("first" if develop else "challenge_revision") or {}, quotas.get("per_revision") or {}

                def allowed(key: str, base: Mapping[str, Any] = base, more: Mapping[str, Any] = more, revised: int = revised) -> int | None:
                    return None if base.get(key) is None else int(base[key]) + revised * int(more.get(key) or 0)

                if develop:
                    limits["verdict_runs"] = _one(sum(bool(run["outputs"].get("counted")) for run in own if run["outputs"].get("formal")), int(first.get("runs") or 0) + int(first.get("revisions") or 0))
                limits["practice_runs"] = _one(sum(int(one.get("runs") or 0) for one in practice), allowed("practice_runs"))
                limits["control_steps"] = _one(sum(int(one.get("steps") or 0) for one in practice), allowed("control_steps"))
                spent, applied = _observations(rows, spans)
                limits["observation_queries"] = _one(spent, allowed("observation_queries"), applied=applied, reached_as_applied=isinstance(applied, int) and spent >= applied)
                tokens = per_stage.get("actor_develop" if develop else "actor_challenge_revision")
            elif role == "proposer":
                asked, quota = int(challenge.get("questions") or 0), quotas.get("proposer_question") or {}
                spent, applied = _observations(rows, spans)
                limits["questions"] = _one(sum(event.get("kind") == "proposer_question" and event.get("retest_of") is None for event in events), asked)
                limits["observation_queries"] = _one(spent, int(quota.get("observation_queries") or 0) * asked, applied=applied, reached_as_applied=isinstance(applied, int) and spent >= applied)
                limits["scene_checks"] = _one(sum(event.get("kind") == "proposer_scene_check" for event in events), int(quota.get("scene_checks") or 0) * asked)
                tokens = per_stage.get("proposer_question")
                tokens = None if tokens is None else int(tokens) * asked
            else:
                closed = (done.get("curate:release") or {}).get("episodes")
                limits["episodes"] = _one(closed.get("spent", NOT_ON_RECORD) if isinstance(closed, Mapping) else NOT_ON_RECORD if closed is None else closed, (done.get("curate:setup") or {}).get("limit"))
                tokens = per_stage.get("curator_round")
            of_stage = [sid for sid in dict.fromkeys(mine) if stage_of(sid) == stage]
            open_ = sum(sid not in done for sid in of_stage)
            limits["budget_tokens"] = _one(_tokens(events, role, stage, len(of_stage), open_), tokens, open_turns=open_, own_usage=((own_usage or {}).get(role) or {}).get(stage, NOT_ON_RECORD))
            end = done.get(f"{stage}:end") or (done.get("machine:late") if stage.startswith("late") else None) or {}
            stages[stage] = {"limits": limits, "limits_reached": [name for name, one in limits.items() if one["reached"] or one.get("reached_as_applied")],
                             "turns_ended": dict(Counter(str((done.get(sid) or {}).get("ended", "open")) for sid in of_stage)),
                             "ended_by": end.get("ended_by", NOT_ON_RECORD), "outcome": end.get("outcome")}
        told[role] = {"turns": _one(len(mine) - back[role], (budgets.get("turns_per_task") or {}).get(role)), "stages": stages}
    judged = done.get("machine:first_judged") or {}
    revisions = [event for event in events if event.get("kind") == "challenge_revision"]
    told["task"] = {"first_program": {key: judged.get(key) for key in ("judgement", "why")} if judged else None,
                    "challenge_revisions": _one(len(revisions), challenge.get("revisions")),
                    "late_revisions": _one(sum(event.get("kind") == "late_revision_tested" for event in events), challenge.get("late_revisions"))}
    return told


# ------------------------------------------------------------------------------------------------ the final stage
def finals(events: Sequence[Mapping[str, Any]], tasks: Sequence[str]) -> dict[str, Any]:
    """The tasks by how their final evaluation ended, from ``F:done``. A record of 1.0 has no ``outcome``: a task with runs was evaluated, one
    whose row says ``unresolved`` was not. Before the final stage every task is ``not_reached``."""
    row_of: dict[str, Mapping[str, Any]] = {}
    for event in events:
        if event.get("kind") == "step_done" and event.get("step") == "F:done":
            row_of = {str(row.get("task")): row for row in (event.get("outputs") or {}).get("tasks") or ()}
    by_task = {}
    for n, task in enumerate(tasks, 1):
        row = row_of.get(task)
        outcome = "not_reached" if row is None else str(row["outcome"]) if row.get("outcome") else EVALUATED if row.get("verified") is not None else UNRESOLVED if row.get("why") == UNRESOLVED else "no_relinking" if row.get("why") else NOT_ON_RECORD
        by_task[f"T{n}"] = {"task": task, "outcome": outcome, "why": None if row is None else row.get("why"), "compatibility": None if row is None else row.get("compatibility", NOT_ON_RECORD),
                            "control_runs": None if row is None else len(row.get("control") or ())}
    return {"by_outcome": dict(Counter(one["outcome"] for one in by_task.values())), "evaluated": [T for T, one in by_task.items() if one["outcome"] == EVALUATED], "by_task": by_task}


def over_evaluated(told: Mapping[str, Any], per_task: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """The fresh starts of the evaluated tasks alone, by measure, from the tallies of each task: what the final programs that ran are worth. A task without
    one is in ``by_outcome`` and not here."""
    measures: dict[str, Tally] = {}
    for T in told["evaluated"]:
        for name, one in ((per_task.get(T) or {}).get("final_robustness") or {}).items():
            tally = Tally(name, *(one[key] for key in ("met", "not_met", "undetermined", "invalid", "missing")))
            measures[name] = measures[name] + tally if name in measures else tally
    return {name: tally.told() for name, tally in measures.items()}


# ------------------------------------------------------------------------------------------------ what kind of campaign it is
def mode_of(raw: Mapping[str, Any]) -> dict[str, Any]:
    """``learning``, or ``zero_token_evaluation``: a campaign that only runs the programs of a checkpoint (section ``evaluation``). The latter learns nothing
    and its programs ran ``as_frozen`` or were ``linked`` with another framework: two questions, never pooled (:data:`friday_one.conditions.PROTOCOLS`).
    ``initial_library``: the checkpoint a learning campaign started from (``library.initial``); evidence it carries was made elsewhere."""
    given = raw.get("evaluation") if isinstance(raw.get("evaluation"), Mapping) else None
    library = raw.get("library") if isinstance(raw.get("library"), Mapping) else {}
    programs = None if given is None else given.get("programs", "as_frozen")
    if programs not in (None, "as_frozen", "linked"):
        raise ValueError(f"the programs of an evaluation ran as_frozen or linked, not {programs!r}")
    return {"kind": "learning" if given is None else "zero_token_evaluation", "programs": programs, "checkpoint": None if given is None else given.get("manifest_sha256"), "initial_library": library.get("initial")}


def mode_lines(mode: Mapping[str, Any]) -> list[str]:
    out: list[str] = []
    if mode["kind"] != "learning":
        how = "as frozen" if mode["programs"] == "as_frozen" else "linked anew with this framework, so they are other programs than the frozen ones"
        out += [f"**This is no learning campaign.** It runs the programs of a checkpoint ({mode['checkpoint']}) without a model; they ran {how}. Its successes are not pooled with those of a learning campaign, "
                "nor those of linked programs with those of programs as frozen.", ""]
    return out


# ------------------------------------------------------------------------------------------------ words
def _limit(one: Mapping[str, Any]) -> str:
    more = f" (applied {_cell(one['applied'])})" if one.get("applied") not in (None, one["registered"]) else f" ({one['open_turns']} open turns not in it)" if one.get("open_turns") and one["used"] != NOT_ON_RECORD else ""
    own = one.get("own_usage")
    more += f" (as charged; the processes' own usage {_cell(own)})" if isinstance(own, int) and isinstance(one["used"], int) and own < one["used"] else ""
    return f"{_cell(one['used'])} of {_cell(one['registered'])}{more}"


def _cell(value: Any) -> str:
    return "—" if value is None else NOT_ON_RECORD.replace("_", " ") if value == NOT_ON_RECORD else f"{value:,}" if isinstance(value, int) else str(value)


def _mark(value: Any, closed: bool) -> str:
    if not isinstance(value, Mapping):
        return ("never" if closed else "not yet") if value is None else _cell(value)
    tokens = value["budget_tokens"]
    return f"{value['s'] / 60:.1f} min; " + (f"{tokens / 1e3:,.0f} k" if isinstance(tokens, int) else _cell(tokens))


def lines(told: Mapping[str, Any]) -> list[str]:
    tasks = told["per_task"]
    out = ["## What each task's records answer beside its outcome", "", "### The first of each thing: minutes from the task's opening; the Actor's budget tokens until then", "",
           "| task | " + " | ".join(name.replace("_", " ") for name in MILESTONES) + " |", "|---|" + "---|" * len(MILESTONES)]
    out += [f"| {T} | " + " | ".join(_mark(one["milestones"][name], one["verdicts"]["resolved"] is not None) for name in MILESTONES) + " |" for T, one in tasks.items()]
    total = told["verdicts"]
    out += ["", "### The verdict runs", "", f"Of {total['runs']} verdict runs, {total['invalid']} invalid; of the {total['valid']} valid, {total['goal_met']} met the goal ({total['goal_and_quality_met']} of them with both principles, "
            f"{total['goal_met_refused_on_quality']} refused on quality, {total['goal_met_quality_undetermined']} with an undecided principle) and {total['goal_failed']} did not.", ""]
    if total["refused_on_quality_by"]:
        out += ["Refused on quality by: " + "; ".join(f"{name.replace('_', ' ')} {count}" for name, count in total["refused_on_quality_by"].items()) + ".", ""]
    without = total["tasks_that_ended_without_an_accepted_program_though_a_run_met_the_goal"]
    if without:
        out += [f"Without an accepted program although a verdict run met the goal: {', '.join(without)}. These tasks failed the quality standard, not the task's goal.", ""]
    out += ["| task | verdict run | class | decided by |", "|---|---|---|---|"]
    out += [f"| {T} | {row['run']} | {row['class'].replace('_', ' ')} | {', '.join(name.replace('_', ' ') for name in row['decided_by']) or '—'} |" for T, one in tasks.items() for row in one["verdicts"]["rows"]]
    out += ["", "### How far the registered limits were used", "", "`applied`: the limit the Host's counter held, where the record shows it. A limit is reached when all of it was used; whether it ended the stage is the stage's own word.", "",
            "| task | role | stage | used of registered | reached | turns ended | the stage's word |", "|---|---|---|---|---|---|---|"]
    for T, one in tasks.items():
        for role, item in one["reach"].items():
            for stage, limit in (item.get("stages") or {}).items() if isinstance(item, Mapping) else ():
                used = "; ".join(f"{name.replace('_', ' ')} {_limit(told_)}" for name, told_ in limit["limits"].items())
                out.append(f"| {T} | {role} | {stage} | {used} | {', '.join(limit['limits_reached']).replace('_', ' ') or 'none'} | {', '.join(f'{count} {word}' for word, count in limit['turns_ended'].items())} | "
                           f"{_cell(limit['ended_by'])}{' (' + str(limit['outcome']) + ')' if limit['outcome'] else ''} |")
    for T, one in tasks.items():
        why = ((one["reach"].get("task") or {}).get("first_program") or {}).get("why") if isinstance(one["reach"].get("task"), Mapping) else None
        if why:
            out.append(f"\n{T}, the first program: {why}.")
    final = told["finals"]
    out += ["", "### The final evaluation, by how it ended", "", "; ".join(f"{count} {word.replace('_', ' ')}" for word, count in final["by_outcome"].items()) + ". A success is told of the evaluated tasks only; a task without a final program is counted here and has no success of zero.", ""]
    fresh = (final.get("fresh_starts") or {}).get(str(Measure.OUTCOME))
    if fresh:
        out += [f"Fresh starts of the evaluated tasks, completed with both principles: {fresh['words']}.", ""]
    return out


def host_only_lines(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    if not rows:
        return []
    out = ["## HOST-ONLY: what refused each verdict run, and where it arose", "", "Measures and references no role is told. Never copied into anything a role reads.", "",
           "| task | run | principle | effect | thing | control steps | measure | reference | robust | planner step | calls |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for item in rows:
        if item["findings"] == NOT_ON_RECORD:
            out.append(f"| {item['T']} | {item['run']} | not on record: {item['why']} | | | | | | | | |")
            continue
        for row in item["findings"]:
            measure, reference = row["measure"] or {}, row["reference"] or {}
            value = measure.get("value")
            out.append(f"| {item['T']} | {item['run']} | {row['principle']} | {row['effect']} | {row['thing'] or 'the goal'} | {row['steps'][0]}–{row['steps'][1]}{' (read at the end)' if row['read_at_the_end'] else ''} | "
                       f"{measure.get('name', '—')} {f'{value:.4g}' if isinstance(value, (int, float)) else _cell(value)} {measure.get('unit') or ''} | {_cell(reference.get('value'))} | {'yes' if row['robust'] else 'no'} | "
                       f"{', '.join(str(step['index']) + ' ' + str(step['skill']) + ' (' + str(step['judgement']) + ')' for step in row['planner_steps']) or 'none'} | {', '.join(str(call['action']) for call in row['calls']) or 'none'} |")
    return out + [""]


def of_tasks(directory: Path | str, raw: Mapping[str, Any], log: Sequence[Mapping[str, Any]], opened: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """``opened``: per task ``{T, k, begin, first_file, events, runs, resolved, own_usage}``. The host-only part is under its own key."""
    per_task, host_only = {}, []
    for one in opened:
        found = verdicts(one["runs"])
        found["resolved"] = one["resolved"]
        per_task[one["T"]] = {"milestones": milestones(directory, one["k"], one["begin"], one["runs"], first_file=one["first_file"]), "verdicts": found,
                              "reach": reach(directory, one["k"], raw, one["events"], one["runs"], own_usage=one.get("own_usage"))}
        host_only += [{"T": one["T"], **attributed(directory, row["run"])} for row in found["rows"] if row["class"] in ("goal_met_refused_on_quality", "goal_met_quality_undetermined", "goal_failed")]
    return {"per_task": per_task, "verdicts": verdicts_of_all({T: one["verdicts"] for T, one in per_task.items()}), "finals": finals(log, list(raw.get("tasks") or ())), "host_only": {"attribution": host_only}}
