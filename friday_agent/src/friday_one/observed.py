"""What held while the campaign ran, read from its records: monitoring, cut answers, compactions, the size of the records.

These are facts a table of results takes for granted. A run is only a monitored execution when its monitor answered: a
monitor that raises at every check is read as ``unknown`` and ``continue``, the run stays valid, and nothing stops. Three
recorded facts of a run's monitor are counted apart (:func:`friday_one.monitor_dry.health`, the one reading of them): it *ran*
(a check that did not raise), it *answered* (a goal or progress status other than ``unknown``), it *acted* (a deviation event, or
a request other than ``continue``). Beside them the state of the whole run: ``held`` (no check raised), ``partly``, ``void``
(every check raised) or ``none`` (no check was made).

An answer cut at the model's output maximum and a conversation compacted by the client cost tokens and context that no
other figure shows.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .monitor_dry import health_of

STATES = ("held", "partly", "void", "none")
FACTS = ("ran", "answered", "acted")


def _rows(path: Path, mark: str) -> list[dict[str, Any]]:
    """The rows of a file whose line holds ``mark``: a run's record is read once, and only those lines are parsed."""
    told = []
    try:
        with open(path, encoding="utf-8") as stream:
            for line in stream:
                if mark in line:
                    try:
                        item = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(item, dict):
                        told.append(item)
    except OSError:
        pass
    return told


# ------------------------------------------------------------------------------------------------ monitoring
def monitor_of(directory: Path) -> dict[str, Any] | None:
    """The health of one run's monitor from its public record, with its ``state``; None where the run kept no record."""
    if not (directory / "record.jsonl").is_file():
        return None
    told = health_of(directory)
    return {**told, "state": "none" if not told["checks"] else "void" if not told["ran"] else "partly" if told["raised"] else "held"}


def monitoring(directory: Path | str, runs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The runs of one task by class: how many were monitored, in how many the monitor was void, and the checks."""
    told: dict[str, Any] = {}
    for run in runs:
        outputs = run["outputs"].get("run") if isinstance(run["outputs"].get("run"), Mapping) else {}
        if run["class"] == "look" or not run.get("name") or not outputs:
            continue
        one = monitor_of(Path(directory) / "run-root" / "public" / str(run["name"]))
        into = told.setdefault(run["class"], {"runs": 0, **dict.fromkeys(STATES, 0), "no_record": 0, **dict.fromkeys(FACTS, 0), "checks": 0, "raised": 0, "not_judged": 0, "errors": {}})
        into["runs"] += 1
        if one is None:
            into["no_record"] += 1
            continue
        into[one["state"]] += 1
        for key in (*FACTS, "checks", "raised", "not_judged"):
            into[key] += int(one[key])  # a fact counts the run once
        for error, count in one["errors"].items():
            into["errors"][error] = into["errors"].get(error, 0) + count
    return told


def merged(tasks: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """The same over all tasks, by class."""
    told: dict[str, Any] = {}
    for by_class in tasks.values():
        for name, one in by_class.items():
            into = told.setdefault(name, {})
            for key, value in one.items():
                if key == "errors":
                    errors = into.setdefault(key, {})
                    for error, count in value.items():
                        errors[error] = errors.get(error, 0) + count
                else:
                    into[key] = into.get(key, 0) + value
    return told


# ------------------------------------------------------------------------------------------------ the client's answers
def client_events(directory: Path | str, k: int, role: str) -> dict[str, Any]:
    """The role's answers cut at the output maximum (its kept transcripts: an assistant message whose ``stop_reason`` is
    ``max_tokens``, each message once) and the compactions of its conversation (the turns' streams)."""
    place = Path(directory) / "tasks" / f"T{k}" / role / "host"
    cut: dict[str, int] = {}
    for path in sorted((place / "transcripts").glob("*.jsonl")) if (place / "transcripts").is_dir() else ():
        for row in _rows(path, "max_tokens"):
            message = row.get("message") if isinstance(row.get("message"), Mapping) else {}
            if message.get("stop_reason") == "max_tokens":
                cut[str(message.get("id"))] = int((message.get("usage") or {}).get("output_tokens") or 0)
    compactions = []
    for path in sorted((place / "turns").glob("*/stream.jsonl")) if (place / "turns").is_dir() else ():
        for row in _rows(path, "compact_boundary"):
            if row.get("subtype") == "compact_boundary":
                told = row.get("compact_metadata") if isinstance(row.get("compact_metadata"), Mapping) else {}
                compactions.append({"turn": path.parent.name, "tokens_before": told.get("pre_tokens"), "tokens_after": told.get("post_tokens"),
                                    "seconds": None if not isinstance(told.get("duration_ms"), (int, float)) else told["duration_ms"] / 1000.0})
    return {"answers_cut_at_the_output_maximum": len(cut), "output_tokens_of_the_cut_answers": sum(cut.values()), "compactions": compactions}


def open_turns(events: Sequence[Mapping[str, Any]]) -> list[str]:
    """Turns that began and have no end in the task's log. What such a turn uses stands in no record until it ends: a sum of
    tokens is then what the ended turns used, and a zero is no measurement."""
    ended = {event.get("step") for event in events if event.get("kind") == "step_done"}
    return list(dict.fromkeys(str(event["step"]) for event in events if event.get("kind") == "step_started" and str(event.get("step") or "").startswith("turn:") and event["step"] not in ended))


def attempts(events: Sequence[Mapping[str, Any]], role: str) -> dict[str, Any]:
    """Attempts of the role's turns that ended without a result: ``turn_charged`` rows (what they used, counted by the budgets) and
    ``turn_refused`` rows (no client was started). A campaign of framework 1.0 writes neither: ``recorded`` is then false, and what a cut attempt
    used is only in the sessions ledger."""
    mine = [event for event in events if event.get("role") == role]
    charged, refused = ([event for event in mine if event.get("kind") == kind] for kind in ("turn_charged", "turn_refused"))
    return {"recorded": bool(charged or refused), "ended_without_a_result": len(charged), "budget_tokens": sum(int(event.get("budget_tokens") or 0) for event in charged),
            "full_tokens": sum(int(event.get("full_tokens") or 0) for event in charged), "uncounted": sum(bool(event.get("uncounted")) for event in charged), "refused_before_a_client": len(refused)}


# ------------------------------------------------------------------------------------------------ rules as the code applied them
def rules_as_applied(version: Any, tasks: Sequence[Mapping[str, Any]]) -> list[str]:
    """Where a registration of framework 1.0 and its code say different things, the rule the figures of this report were made by. A later
    framework changes some of them: nothing is said of it here."""
    if not str(version or "").startswith("1.0.0"):
        return []
    unresolved = [item for item in tasks if item.get("resolved") is False]
    skipped = [item["T"] for item in unresolved if not item.get("curator_turns")]
    return [
        "`verified` (a replacement experiment): one lost or untested start fails it; a start that settled nothing (no valid run, or not met and then met) is passed over once enough others are kept. "
        "The registration's text asks for no unresolved start.",
        "The integrity check at a start of the campaign hashes the Python files of the frozen tree; the roles' pages and the kit's data files are hashed in the freeze and not compared again.",
        "After an unresolved task the Curator is opened only for an open conflict; the registration's text has it see that task's records. "
        + (f"Unresolved here: {', '.join(item['T'] for item in unresolved)}; without a Curator session: {', '.join(skipped) or 'none'}." if unresolved else "No settled task of this campaign is unresolved."),
    ]


# ------------------------------------------------------------------------------------------------ the size of the records
def sizes(directory: Path | str, runs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Bytes a run's records held when its summary was written, by class: the middle run, the smallest and the largest. What a
    later step compresses or removes is not in it."""
    by_class: dict[str, list[int]] = {}
    for run in runs:
        try:
            summary = json.loads((Path(directory) / "run-root" / "host_only" / str(run.get("name")) / "summary.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        told = summary.get("resources") or {}
        if isinstance(told.get("public_bytes"), int):
            by_class.setdefault(run["class"], []).append(told["public_bytes"] + int(told.get("host_only_bytes") or 0))
    return {name: {"runs": len(values), "median_bytes": sorted(values)[len(values) // 2], "smallest_bytes": min(values), "largest_bytes": max(values), "total_bytes": sum(values)}
            for name, values in by_class.items()}


# ------------------------------------------------------------------------------------------------ the report's lines
def lines(told: Mapping[str, Any]) -> list[str]:
    out = ["## What held while it ran", "", "### Monitored execution", "",
           "A run is monitored only where its monitor ran. Three facts of a run, kept apart: the monitor ran (a check did not raise), it answered (a goal or progress status other than `unknown`), it acted (a deviation, "
           "or a request other than `continue`). `void`: every check of the run raised and was read as `unknown`, `continue`; the run went on unmonitored and stayed valid.", "",
           "| task | runs of class | runs | with checks | ran | answered | acted | no check raised | some raised | void | checks | raised |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    whole: Counter = Counter()
    for T, by_class in told["monitoring"].items():
        for name, one in by_class.items():
            checked = one["held"] + one["partly"] + one["void"]
            out.append(f"| {T} | {name} | {one['runs']} | {checked} | {one['ran']} | {one['answered']} | {one['acted']} | {one['held']} | {one['partly']} | {one['void']} | {one['checks']} | {one['raised']} |")
            whole.update({key: one[key] for key in ("runs", *STATES, *FACTS, "checks", "raised")})
            whole["checked"] += checked
    if len(told["monitoring"]) > 0:
        out.append(f"| all | all | {whole['runs']} | {whole['checked']} | {whole['ran']} | {whole['answered']} | {whole['acted']} | {whole['held']} | {whole['partly']} | {whole['void']} | {whole['checks']} | {whole['raised']} |")
    if whole["checks"] and whole["raised"] == whole["checks"]:
        out += ["", f"**No run of this campaign was monitored: all {whole['checks']} checks of its {whole['checked']} runs with checks raised.** No figure of this report is a figure of monitored execution."]
    elif whole["void"] or whole["partly"]:
        out += ["", f"**{whole['void']} runs were not monitored and {whole['partly']} only in part** ({whole['raised']} of {whole['checks']} checks raised)."]
    elif whole["checks"]:
        out += ["", f"Every one of the {whole['checks']} checks ran."]
    errors: Counter = Counter()
    for by_class in told["monitoring"].values():
        for one in by_class.values():
            errors.update(one["errors"])
    if errors:
        out += ["", "What the checks raised: " + "; ".join(f"`{error}` {count} times" for error, count in errors.most_common(6)) + "."]
    out += ["", "### Answers cut and conversations compacted", "", "| task | role | answers cut at the output maximum (their output tokens) | compactions (tokens before → after) |", "|---|---|---|---|"]
    for T, roles in told["client"].items():
        for role, one in roles.items():
            folded = "; ".join(f"turn {item['turn']}: {item['tokens_before']} → {item['tokens_after']}" for item in one["compactions"]) or "0"
            out.append(f"| {T} | {role} | {one['answers_cut_at_the_output_maximum']} ({one['output_tokens_of_the_cut_answers']}) | {folded} |")
    cut = [(T, role, one["attempts"]) for T, roles in told["client"].items() for role, one in roles.items() if one.get("attempts", {}).get("recorded")]
    if cut:
        out += ["", "| task | role | attempts that ended without a result | their budget tokens | their full tokens | with tokens nobody could count | refused before a client started |", "|---|---|---|---|---|---|---|"]
        out += [f"| {T} | {role} | {one['ended_without_a_result']} | {one['budget_tokens']} | {one['full_tokens']} | {one['uncounted']} | {one['refused_before_a_client']} |" for T, role, one in cut]
    if told.get("rules"):
        out += ["", "### The rules as the code applied them, where the registration's text differs", ""] + [f"- {one}" for one in told["rules"]]
    out += ["", "### Size of the runs' records when they were written", "", "| task | runs of class | runs | median | smallest | largest | total |", "|---|---|---|---|---|---|---|"]
    for T, by_class in told["sizes"].items():
        for name, one in by_class.items():
            out.append(f"| {T} | {name} | {one['runs']} | " + " | ".join(f"{one[key] / 1e9:.2f} GB" for key in ("median_bytes", "smallest_bytes", "largest_bytes", "total_bytes")) + " |")
    return out + [""]
