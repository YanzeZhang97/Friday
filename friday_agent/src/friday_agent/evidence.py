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
file for each episode and an index with one line for each. With ``executed``
it also writes, for each skill named, a table of every execution of that
skill in the episodes, one line each, with the binding that was executed
beside how it ended and how it was judged (framework 0.18.0): what a model
learns of a skill across episodes needs both, and a digest of an episode
holds the outcome only. An episode whose search validated motions, or that asked the
planner that checks collisions, has a part ``motion`` (framework 0.19.0): what
each validation said, every request to that planner with its verdict, and
every trajectory that was sent with how it ended; an episode without such
rows has no such part. Since framework 0.21.2 every action of an episode has
a row of its own, and the part restates them too (``actions``): the tool, the
control steps it sent, how it ended, and whether what it sent was a path that
planner issued, with the control steps counted on such paths and off them.

Everything is read from the public record of the episode (its
``record.jsonl``), or from an export of it, which is made from the public
record: no file of the host is opened. Every entry of a digest is a named
field picked from a public row, so nothing a row holds besides these
fields can be carried along. A digest restates rows. It adds no judgement
of the host, and it does not say whether a task succeeded or whether an
event was right. It is a way in: the exports and the records hold the
detail, and a digest names the control step of everything it tells, so
that the detail can be looked up where it is needed and nowhere else.

Framework 0.59.3: :func:`write_digests` has the digests of its episodes made side by side, by a few processes
(:class:`friday_agent.side_by_side.Ahead`), and takes each when its turn comes. A digest is made of one episode's
record and of nothing else, so the files it writes are the files it wrote; :func:`write_digests_in_turn` is the code
of 0.59.2, kept to compare with.
"""

from __future__ import annotations

import contextlib
import json
import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import side_by_side
from friday_agent.providers import public_row
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import read_rows
from friday_agent.trajectory import PLANNER_EVENT

INDEX_FILE = "index.md"
SOURCE = "public record only"
TEXT = 300  # characters of a text of a row that a digest keeps
LISTED = 40  # entries of a list that a digest keeps
EXECUTED_PREFIX = "executed-"  # the table of the executions of one skill: executed-<skill>.csv
CELL = 60  # characters of a text in a cell of that table
_SKILL = re.compile(r"[a-z][a-z0-9_]{0,59}")
# The rows of the planner that checks collisions (framework 0.19.0), the row of every action (framework 0.21.2), and
# the rows of a release that was checked (framework 0.35.0).
MOTION_EVENTS = ("motion_plan", "motion_execution", "action_execution", "motion_check", "release_check", "release_execution")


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
            "motion": [row for row in rows if row.get("event") in MOTION_EVENTS],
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
            "motion": [row for row in _jsonl(source / "trace" / "other-events.jsonl") if row.get("event") in MOTION_EVENTS],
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
    motion = _motion(told)
    if motion is not None:
        digest["motion"] = motion
    return digest


def _plain_list(value: Any) -> list[Any] | None:
    """A short list of plain mappings as a row holds it (texts cut); ``None`` for anything else."""
    if not isinstance(value, list):
        return None
    kept = []
    for item in value[:LISTED]:
        if not isinstance(item, Mapping):
            return None
        kept.append({str(key): (_cut(entry) if isinstance(entry, str) else entry) for key, entry in item.items() if entry is None or isinstance(entry, str | int | float | bool)})
    return kept


def _motion(told: Mapping[str, Any]) -> dict[str, Any] | None:
    """What an episode's public rows say of validated motion (framework 0.19.0); ``None`` when they say nothing.

    ``validations``: what each validation of a first step said, by search. ``plans``: every request to the planner
    that checks collisions, with its verdict. ``executions``: every trajectory that was sent, whether that planner
    issued it, whether it was checked at all, and how it ended. ``actions`` (framework 0.21.2): every action that was
    asked, the control steps it sent, how it ended and whether what it sent was a path that planner issued. ``checks``
    (framework 0.23.0): every check of a path a program proposed, with its verdict. Each entry restates named fields of
    one public row. An answer about a start the arm was not at (`motion.given_start`, 1.0.1) says so, in ``checks`` and in
    ``release_checks``, and is counted apart: no path and no release was validated by it.
    """
    validations: list[dict[str, Any]] = []
    for row in told["planner"]:
        if row.get("kind") != "search" or not isinstance(row.get("validations"), list):
            continue
        for item in row["validations"]:
            if isinstance(item, Mapping):
                validations.append(
                    {
                        "search": row.get("index"),
                        "at_step": row.get("step_index"),
                        "skill": item.get("skill"),
                        "key": item.get("key"),
                        "status": item.get("status"),
                        "evidence": _cut(item.get("evidence")),
                        "motions": _plain_list(item.get("motions")),
                        "reused": item.get("reused"),
                    }
                )
    plans = [
        {"at_step": row.get("step_index"), **{name: row.get(name) for name in ("status", "kind", "carried", "absent", "hold_orientation", "start", "waypoints", "planned_waypoints", "duration_s", "max_orientation_deviation_deg")}}
        for row in told.get("motion") or ()
        if row.get("event") == "motion_plan"
    ]
    executions = [
        {"at_step": row.get("step_index"), **{name: row.get(name) for name in ("issued", "collision_aware", "planner", "within", "outcome", "steps", "waypoints", "waypoints_not_sent")},
         **({"checked_by": row["checked_by"]} if "checked_by" in row else {})}
        for row in told.get("motion") or ()
        if row.get("event") == "motion_execution"
    ]

    def of_a_given_start(row: Mapping[str, Any]) -> dict[str, Any]:
        return {name: row.get(name) for name in ("start", "start_is_measured", "ok") if name in row} if row.get("start") == "given" else {}

    checks = [
        {"at_step": row.get("step_index"), **of_a_given_start(row), **{name: row.get(name) for name in ("status", "kind", "targets", "carried", "absent", "waypoints", "duration_s", "hand_travel_m", "max_line_deviation_m", "max_orientation_deviation_deg", "first_infeasible_point", "at_fraction", "at_target") if name in row}}
        for row in told.get("motion") or ()
        if row.get("event") == "motion_check"
    ]
    actions = [
        # `tracking` and what goes with it (framework 0.34.0): how the last joint path of the action was followed; beside
        # `checked_path`, which says whether the path was checked against the scene. `checked_release` (0.35.0).
        {"at_step": row.get("step_index"), **{name: row.get(name) for name in ("action", "steps", "outcome", "checked_path", "checked_by", "checked_release", "action_completed", "error_code", "tracking", "tracking_waited_steps", "tracked_paths") if name in row}}
        for row in told.get("motion") or ()
        if row.get("event") == "action_execution"
    ]
    releases = [
        {"at_step": row.get("step_index"), **of_a_given_start(row), **{name: row.get(name) for name in ("status", "phase", "kind", "part", "gap_m", "on_support", "at_opening", "at_descent_point", "first_infeasible_point", "at_fraction", "at_target", "descent_points", "withdrawal_points", "support_contact_at_fraction", "release_window", "opening_from", "clearance_m", "unseen_share", "carried", "support") if name in row}}
        for row in told.get("motion") or ()
        if row.get("event") == "release_check"
    ]
    released = [
        {"at_step": row.get("step_index"), **{name: row.get(name) for name in ("outcome", "reason", "steps", "window_point", "joint_error_rad", "opening_steps") if name in row}}
        for row in told.get("motion") or ()
        if row.get("event") == "release_execution"
    ]
    if not validations and not plans and not executions and not actions and not checks and not releases and not released:
        return None

    def counted(rows: list[dict[str, Any]], name: str) -> dict[str, int]:
        found: dict[str, int] = {}
        for row in rows:
            found[str(row.get(name))] = found.get(str(row.get(name)), 0) + 1
        return dict(sorted(found.items()))

    def by_status(name: str, rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
        asked_there = [row for row in rows if row.get("start") == "given"]
        return {f"{name}_by_status": counted([row for row in rows if row.get("start") != "given"], "status"), **({f"{name}_from_a_given_start_by_status": counted(asked_there, "status")} if asked_there else {})}

    return {
        "validations": validations[: 2 * LISTED],
        "plans": plans[: 4 * LISTED],
        "executions": executions[: 4 * LISTED],
        "counts": {
            "validations": counted(validations, "status"),
            "plans": counted(plans, "status"),
            "executions": counted(executions, "outcome"),
            "unchecked_executions": sum(1 for row in executions if row["collision_aware"] is not True),
            **(
                {
                    "actions": counted(actions, "outcome"),
                    "control_steps_on_checked_paths": sum(int(row.get("steps") or 0) for row in actions if row.get("checked_path") is True),
                    "control_steps_not_on_checked_paths": sum(int(row.get("steps") or 0) for row in actions if row.get("checked_path") is not True),
                }
                if actions
                else {}
            ),
            # Framework 0.34.0: how the joint paths of the actions were followed. An episode recorded before it has no such entry.
            **(
                {
                    "tracking": counted([row for row in actions if "tracking" in row], "tracking"),
                    "control_steps_the_arm_was_waited_for": sum(int(row.get("tracking_waited_steps") or 0) for row in actions),
                }
                if any("tracking" in row for row in actions)
                else {}
            ),
        },
        # Framework 0.21.2. An episode recorded before it has no such rows and its digest is what it was.
        **({"actions": actions[: 8 * LISTED], "actions_omitted": max(0, len(actions) - 8 * LISTED)} if actions else {}),
        # Framework 0.23.0. An episode in which no path was proposed for a check has no such rows and no such entry.
        **({"checks": checks[: 4 * LISTED], **by_status("checks", checks)} if checks else {}),
        # Framework 0.35.0. An episode in which no release was checked has no such rows and no such entries.
        **({"release_checks": releases[: 4 * LISTED], **by_status("release_checks", releases)} if releases else {}),
        **({"release_executions": released[: 4 * LISTED]} if released else {}),
    }


def _difference(predicted: Any, observed: Any) -> float | None:
    """The largest difference between two numbers, or between the numbers of two values of one shape; ``None`` otherwise."""
    if isinstance(predicted, bool) or isinstance(observed, bool):
        return None
    if isinstance(predicted, int | float) and isinstance(observed, int | float):
        return abs(float(predicted) - float(observed))
    if isinstance(predicted, list) and isinstance(observed, list) and len(predicted) == len(observed) and predicted:
        found = [_difference(a, b) for a, b in zip(predicted, observed, strict=True)]
    elif isinstance(predicted, Mapping) and isinstance(observed, Mapping) and predicted and set(predicted) == set(observed):
        found = [_difference(predicted[key], observed[key]) for key in predicted]
    else:
        return None
    return None if any(item is None for item in found) else max(found)


def _cell(value: Any) -> str:
    """A value as one cell of a table of executions: a number to four decimals, a short text without a comma."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.4f}".rstrip("0").rstrip(".") if value == value and abs(value) != float("inf") else ""
    text = " ".join(str(value).split()).replace(",", ";").replace('"', "'")
    return text if len(text) <= CELL else text[: CELL - 3] + "..."


def executed_rows(source: Path | str, skill: str) -> list[dict[str, Any]]:
    """Every execution of ``skill`` in one episode, from its public record or an export of it. Nothing is written.

    Each entry is made of named fields of two rows of the planner's trace,
    the one written when the skill started and the one written when it had
    run: the control steps of both, the parameters of the binding that are
    numbers, texts or truth values, how the execution ended, the judgement,
    the status of the completion check, the number of deviations, and for
    each predicted fact its verdict and, where both values are numbers of
    one shape, the largest difference between the predicted and the observed.
    """
    started: dict[Any, tuple[Any, Mapping[str, Any]]] = {}
    rows: list[dict[str, Any]] = []
    for row in _read(Path(source))["planner"]:
        kind = row.get("kind")
        if kind == "step_start" and row.get("skill") == skill:
            started[row.get("index")] = (row.get("step_index"), row.get("binding") if isinstance(row.get("binding"), Mapping) else {})
        elif kind == "step" and row.get("skill") == skill and row.get("index") in started:
            at, binding = started.pop(row.get("index"))
            parameters = binding.get("parameters") if isinstance(binding.get("parameters"), Mapping) else {}
            execution = row.get("execution") if isinstance(row.get("execution"), Mapping) else {}
            completion = row.get("completion")
            effects: dict[str, dict[str, Any]] = {}
            for effect in (row.get("effects") or ())[:LISTED]:
                if isinstance(effect, Mapping) and isinstance(effect.get("fact"), str):
                    effects[effect["fact"]] = {"verdict": effect.get("verdict"), "difference": _difference(effect.get("predicted"), effect.get("observed"))}
            ended = row.get("step_index")
            rows.append(
                {
                    "started_at_step": at,
                    "ended_at_step": ended,
                    "control_steps": ended - at if type(at) is int and type(ended) is int else None,
                    "parameters": {str(name): value for name, value in parameters.items() if value is None or isinstance(value, bool | int | float | str)},
                    "execution": execution.get("status"),
                    "reason": execution.get("reason"),
                    "judgement": row.get("judgement"),
                    "completion": completion.get("status") if isinstance(completion, Mapping) else None,
                    "deviations": len([item for item in (row.get("deviations") or ()) if item]),
                    "effects": effects,
                }
            )
    return rows


def _executed_table(skill: str, episodes: Sequence[tuple[str, str, Path]]) -> str:
    found = [(name, letter, row) for name, letter, source in episodes for row in executed_rows(source, skill)]
    parameters: list[str] = []
    facts: list[str] = []
    for _name, _letter, row in found:
        parameters += [name for name in row["parameters"] if name not in parameters]
        facts += [name for name in row["effects"] if name not in facts]
    header = ["episode", "bundle", "started_at_step", "ended_at_step", "control_steps", *parameters, "execution", "reason", "judgement", "completion", "deviations"]
    for fact in facts:
        header += [fact, f"{fact}_difference"]
    lines = [
        f"# Every execution of the skill `{skill}` in these episodes, one line each. Made from the public records: it restates rows of the planner's trace:",
        "# the parameters of the binding that was executed, the control steps at which the skill started and ended, how its execution ended and why,",
        "# how the planner judged it, the status of its completion check, the number of deviations, and each predicted fact with its verdict and, for",
        "# numbers, the largest difference between what was predicted and what was observed. It is not a judgement of the host, and it does not say",
        "# whether a task succeeded. Episodes with the same letter under bundle ran the same program, skill model and monitor (as in index.md).",
        ",".join(_cell(name) for name in header),
    ]
    for name, letter, row in found:
        cells = [name, letter, row["started_at_step"], row["ended_at_step"], row["control_steps"]]
        cells += [row["parameters"].get(parameter) for parameter in parameters]
        cells += [row["execution"], row["reason"], row["judgement"], row["completion"], row["deviations"]]
        for fact in facts:
            effect = row["effects"].get(fact) or {}
            cells += [effect.get("verdict"), effect.get("difference")]
        lines.append(",".join(_cell(cell) for cell in cells))
    return "\n".join(lines) + "\n"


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


def write_digests(
    directory: Path | str,
    sources: Mapping[str, Path | str] | Sequence[tuple[str, Path | str]],
    *,
    executed: Sequence[str] = (),
) -> list[str]:
    """Write ``<name>.json`` for each episode and ``index.md`` into ``directory``; return the names written.

    ``sources`` maps the name an episode has for its reader to its public
    record or its export. The index has one line for each episode, in the
    order given; episodes with the same letter under *bundle* ran the same
    program, skill model and monitor. ``executed`` names skills: for each,
    ``executed-<skill>.csv`` lists every execution of it in these episodes
    (:func:`executed_rows`), one line each, in the order of the index.

    Framework 0.59.3: the digests are made side by side and each is taken when the turn of its episode comes, so the
    files are written in the order they were, and an episode that cannot be read stops the writing where it stopped
    it (the files of the episodes before it are there, its own and the index are not).
    """
    return _write_digests(directory, sources, executed, _side_by_side)


def write_digests_in_turn(
    directory: Path | str,
    sources: Mapping[str, Path | str] | Sequence[tuple[str, Path | str]],
    *,
    executed: Sequence[str] = (),
) -> list[str]:
    """:func:`write_digests` as 0.59.2 ran it: every digest is made where its turn comes, in this process."""
    return _write_digests(directory, sources, executed, lambda _items: contextlib.nullcontext(evidence_digest))


@contextlib.contextmanager
def _side_by_side(items: Sequence[Any]) -> Iterator[Callable[[Any], dict[str, Any]]]:
    """The digests of the episodes of ``items``, begun in a few processes; what is given tells the digest of one source when it is asked."""
    # What can be handed to a process: a record named by its path. Anything else is read where its turn comes, as it was.
    named = [item[1] for item in items if isinstance(item, tuple) and len(item) == 2 and isinstance(item[1], str | Path)]
    with side_by_side.Ahead(evidence_digest, named) as ahead:
        yield lambda source: ahead.of(source) if isinstance(source, str | Path) else evidence_digest(source)


def _write_digests(
    directory: Path | str,
    sources: Mapping[str, Path | str] | Sequence[tuple[str, Path | str]],
    executed: Sequence[str],
    begin: Callable[[Sequence[Any]], contextlib.AbstractContextManager[Callable[[Any], dict[str, Any]]]],
) -> list[str]:
    if any(type(skill) is not str or _SKILL.fullmatch(skill) is None for skill in executed):
        raise ValueError("a skill whose executions are listed is named by lower-case letters, digits and '_'")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    items = list(sources.items()) if isinstance(sources, Mapping) else list(sources)
    with begin(items) as digest_of:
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
        listed: list[tuple[str, str, Path]] = []
        for name, source in items:
            if not isinstance(name, str) or not name or not all(part.isalnum() for part in name.replace("_", "-").split("-")):
                raise ValueError("an episode of a digest is named by letters, digits, '-' and '_'")
            digest = digest_of(source)
            bundle = digest["bundle_hash"]
            letter = "-" if bundle is None else letters.setdefault(bundle, chr(ord("A") + len(letters)) if len(letters) < 26 else bundle[:8])
            (directory / f"{name}.json").write_text(json.dumps(digest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            written.append(f"{name}.json")
            lines.append(_line(name, letter, digest))
            listed.append((name, letter, Path(source)))
        lines.append("")
        (directory / INDEX_FILE).write_text("\n".join(lines), encoding="utf-8")
        written.append(INDEX_FILE)
        for skill in executed:
            (directory / f"{EXECUTED_PREFIX}{skill}.csv").write_text(_executed_table(skill, listed), encoding="utf-8")
            written.append(f"{EXECUTED_PREFIX}{skill}.csv")
        return written
