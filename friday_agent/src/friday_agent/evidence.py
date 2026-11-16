"""Compact evidence of finished episodes, made from their public records only (framework 0.12.0).

A session spends most of what it uses on what it loads: the exports of the
episodes it is handed are complete, and reading them whole costs more than
the question usually needs (the cost of sessions 0005 to 0008, counted by
Agent A, A-0067). :func:`evidence_digest` gives one episode in a small
dictionary: the plans the planner chose, each executed step with how its
execution ended, the verdict of every predicted effect, its completion
check, its deviations and how it was judged, the revisions, what the
monitors raised and asked for, how the episode and the planner ended, and
the model's own account when it gave one. :func:`write_digests` writes one
file for each episode and an index with one line for each.

Everything is read from the public record of the episode (its
``record.jsonl``), or from an export of it, which is made from the public
record: no file of the host is opened. Every entry of a digest is a named
field picked from a public row, so nothing a row holds besides these
fields can be carried along. A digest restates rows. It adds no judgement
of the host, and it does not say whether a task succeeded or whether an
event was right. It is a way in: the exports and the records hold the
detail, and a digest names the control step of everything it tells, so
that the detail can be looked up where it is needed and nowhere else.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent.providers import public_row
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import read_rows
from friday_agent.trajectory import PLANNER_EVENT

INDEX_FILE = "index.md"
SOURCE = "public record only"
TEXT = 300  # characters of a text of a row that a digest keeps
LISTED = 40  # entries of a list that a digest keeps


def _cut(value: Any) -> str | None:
    if value is None:
        return None
    text = " ".join(str(value).split())
    return text if len(text) <= TEXT else text[: TEXT - 3] + "..."


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _read(source: Path) -> dict[str, Any]:
    """The rows a digest is made from: the planner's trace, the monitors' judgements, their requests, the end."""
    if (source / f"{PUBLIC_RECORD}.jsonl").is_file():
        rows = [row if row.get("record") in ("reset", "step") else public_row(row) for row in read_rows(source, PUBLIC_RECORD)]
        end = next((row for row in rows if row.get("event") == "episode_end"), {})
        program = next((row for row in rows if row.get("event") == "program_end"), {})
        manifest = next((row.get("manifest") or {} for row in rows if row.get("event") == "run_manifest"), {})
        return {
            "planner": [
                {"step_index": row.get("step_index"), **dict(row["planner"])}
                for row in rows
                if row.get("event") == PLANNER_EVENT and isinstance(row.get("planner"), Mapping)
            ],
            "monitors": [row for row in rows if row.get("record") == "monitor"],
            "requests": [row for row in rows if row.get("event") == "monitor_request"],
            "termination_reason": end.get("termination_reason"),
            "declaration": end.get("declaration"),
            "control_steps": sum(1 for row in rows if row.get("record") == "step"),
            "program_ending": program.get("ending"),
            "bundle_hash": manifest.get("bundle_hash"),
        }
    if (source / "episode.json").is_file():
        episode = json.loads((source / "episode.json").read_text(encoding="utf-8"))
        run = json.loads((source / "run.json").read_text(encoding="utf-8")) if (source / "run.json").is_file() else {}
        return {
            "planner": _jsonl(source / "trace" / "search.jsonl"),
            "monitors": _jsonl(source / "trace" / "monitors.jsonl"),
            "requests": [row for row in _jsonl(source / "trace" / "other-events.jsonl") if row.get("event") == "monitor_request"],
            "termination_reason": episode.get("termination_reason"),
            "declaration": episode.get("declaration"),
            "control_steps": episode.get("control_steps"),
            "program_ending": (episode.get("program") or {}).get("ending"),
            "bundle_hash": (run.get("versions") or {}).get("bundle_hash"),
        }
    raise ValueError(f"{source} is neither the public record of an episode nor an export of one")


def _account(row: Mapping[str, Any]) -> dict[str, Any]:
    """The model's own account at the end of an episode, as its row holds it, field by field."""
    request = row.get("revision_request")
    return {
        "task": row.get("task"),
        "requirements": [
            {"name": _cut(item.get("name")), "status": item.get("status"), "evidence": _cut(item.get("evidence"))}
            for item in (row.get("requirements") or ())[:LISTED]
            if isinstance(item, Mapping)
        ],
        "revision_request": None
        if not isinstance(request, Mapping)
        else {
            "what": _cut(request.get("what")),
            "why": _cut(request.get("why")),
            "evidence": [_cut(item) for item in (request.get("evidence") or ())[:LISTED]],
        },
        "evidence": _cut(row.get("evidence")),
        "error": _cut(row.get("error")),
    }


def evidence_digest(source: Path | str) -> dict[str, Any]:
    """One episode in a small dictionary, from its public record or from an export of it. Nothing is written.

    ``source`` is the directory of a public record (it holds ``record.jsonl``)
    or of an export (it holds ``episode.json`` and ``trace/``). Each executed
    step, revision, request and event is told with the control step at which
    its row was written. An episode that ran a fixed program has no plans
    and no steps of a planner; an episode without a monitor has no checks.
    """
    told = _read(Path(source))
    plans: list[list[str]] = []
    steps: list[dict[str, Any]] = []
    revisions: list[dict[str, Any]] = []
    planner_end: dict[str, Any] | None = None
    account: dict[str, Any] | None = None
    ordering = None
    for row in told["planner"]:
        kind, at = row.get("kind"), row.get("step_index")
        if kind == "start":
            ordering = row.get("ordering")
        elif kind == "search":
            chosen = row.get("chosen")
            if isinstance(chosen, Mapping):
                plans.append([str(step.get("skill")) for step in chosen.get("steps") or ()])
        elif kind == "step":
            execution = row.get("execution") or {}
            completion = row.get("completion")
            steps.append(
                {
                    "index": row.get("index"),
                    "at_step": at,
                    "skill": row.get("skill"),
                    "key": row.get("key"),
                    "execution": {"status": execution.get("status"), "reason": _cut(execution.get("reason"))},
                    "effects": {str(effect.get("fact")): effect.get("verdict") for effect in (row.get("effects") or ())[:LISTED] if isinstance(effect, Mapping)},
                    "completion": completion.get("status") if isinstance(completion, Mapping) else None,
                    "deviations": [
                        {"what": _cut(item.get("what")), "evidence": _cut(item.get("evidence"))}
                        for item in (row.get("deviations") or ())[:LISTED]
                        if isinstance(item, Mapping)
                    ],
                    "judgement": row.get("judgement"),
                }
            )
        elif kind == "revision":
            revisions.append(
                {
                    "index": row.get("index"),
                    "at_step": at,
                    "after_judgement": row.get("after_judgement"),
                    "remainder_of_last_plan": list(row.get("remainder_of_last_plan") or ()),
                    "new_plan": list(row.get("new_plan") or ()),
                }
            )
        elif kind == "end":
            counters = row.get("counters")
            planner_end = {
                "at_step": at,
                "goal_observed": row.get("goal_observed"),
                "why": _cut(row.get("why")),
                "counters": dict(counters) if isinstance(counters, Mapping) else None,
            }
            if isinstance(row.get("plans"), list):
                # The planner's own list at its end: one entry for each search that was followed by an executed step.
                plans = [[str(skill) for skill in plan] for plan in row["plans"] if isinstance(plan, list)]
        elif kind == "conclusion":
            account = _account(row)
    events: dict[str, dict[str, Any]] = {}
    asked: list[dict[str, Any]] = []
    for row in told["monitors"]:
        at = row.get("step_index")
        for event in row.get("deviation_events") or ():
            name = str(event.get("event")) if isinstance(event, Mapping) else str(event)
            entry = events.setdefault(name, {"checks": 0, "first_step": at, "last_step": at})
            entry["checks"] += 1
            entry["last_step"] = at
        if row.get("request") not in (None, "continue"):
            asked.append({"request": row.get("request"), "step": at, "monitor": row.get("monitor")})
    outcomes = [
        {"request": row.get("request"), "step": row.get("step_index"), "outcome": row.get("outcome")}
        for row in told["requests"]
        if row.get("outcome") is not None
    ]
    digest: dict[str, Any] = {
        "source": SOURCE,
        "bundle_hash": told["bundle_hash"] if isinstance(told["bundle_hash"], str) else None,
        "ordering": ordering,
        "plans": plans,
        "steps": steps,
        "revisions": revisions,
        "monitor": {"checks": len(told["monitors"]), "events": events, "requests": asked[:LISTED], "request_outcomes": outcomes[:LISTED]},
        "end": {
            "termination_reason": told["termination_reason"],
            "declaration": told["declaration"],
            "control_steps": told["control_steps"],
            "program_ending": told["program_ending"],
        },
        "planner_end": planner_end,
    }
    if account is not None:
        digest["account"] = account
    return digest


def _line(name: str, letter: str, digest: Mapping[str, Any]) -> str:
    end, monitor = digest["end"], digest["monitor"]
    plans = "; ".join(" -> ".join(plan) for plan in digest["plans"]) or "-"
    judged = ", ".join(f"{step['skill']} {step['judgement']}" for step in digest["steps"]) or "-"
    events = "; ".join(f"`{label}`: {entry['checks']}, {entry['first_step']} to {entry['last_step']}" for label, entry in monitor["events"].items()) or "-"
    asked = ", ".join(f"{entry['request']} at {entry['step']}" for entry in monitor["requests"]) or "-"
    planner_end = digest.get("planner_end") or {}
    account = digest.get("account")
    said = "-" if account is None else f"task {account['task']}" + ("; asks for a revision" if account["revision_request"] else "")
    cells = (
        f"`{name}`",
        letter,
        end["control_steps"],
        end["termination_reason"],
        end["declaration"],
        plans,
        judged,
        len(digest["revisions"]),
        planner_end.get("why") or "-",
        events,
        asked,
        said,
    )
    return "| " + " | ".join(str(cell).replace("|", "/").replace("\n", " ") for cell in cells) + " |"


def write_digests(directory: Path | str, sources: Mapping[str, Path | str] | Sequence[tuple[str, Path | str]]) -> list[str]:
    """Write ``<name>.json`` for each episode and ``index.md`` into ``directory``; return the names written.

    ``sources`` maps the name an episode has for its reader to its public
    record or its export. The index has one line for each episode, in the
    order given; episodes with the same letter under *bundle* ran the same
    program, skill model and monitor.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    items = list(sources.items()) if isinstance(sources, Mapping) else list(sources)
    lines = [
        "# The episodes at a glance",
        "",
        "Made from the public records of the episodes: one line for each, with the sequences the planner chose, how",
        "each executed skill was judged, the revisions, how the planner and the episode ended, what the monitor raised",
        "and asked for, and what the model said of the episode at its end when it gave an account. It restates rows of",
        "the records. It is not a judgement of the host, and it does not say whether a task succeeded or whether an",
        "event was right. `<episode>.json` here has the same episode step by step, each entry with its control step;",
        "the full record of an episode is where you were told the episodes are.",
        "",
        "Episodes with the same letter under *bundle* ran the same program, skill model and monitor, unchanged.",
        "",
        "| episode | bundle | control steps | ended by | declaration | sequences chosen | executed skills as judged | revisions | the planner ended | events: checks, first to last step | asked at step | own account |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    written: list[str] = []
    letters: dict[str, str] = {}
    for name, source in items:
        if not isinstance(name, str) or not name or not all(part.isalnum() for part in name.replace("_", "-").split("-")):
            raise ValueError("an episode of a digest is named by letters, digits, '-' and '_'")
        digest = evidence_digest(source)
        bundle = digest["bundle_hash"]
        letter = "-" if bundle is None else letters.setdefault(bundle, chr(ord("A") + len(letters)) if len(letters) < 26 else bundle[:8])
        (directory / f"{name}.json").write_text(json.dumps(digest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        written.append(f"{name}.json")
        lines.append(_line(name, letter, digest))
    lines.append("")
    (directory / INDEX_FILE).write_text("\n".join(lines), encoding="utf-8")
    written.append(INDEX_FILE)
    return written
