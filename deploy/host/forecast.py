"""What a campaign has used, and what it will have used when its last task is closed. Host side, CPU, read-only.

    deploy/friday campaign forecast [--every N] [--as-of TASKS] [--of TASKS] [--json]
    python3 deploy/host/forecast.py --campaign DIR [--every N] [--as-of TASKS] [--of TASKS] [--json]

It reads the ledger, the registration of the sequence with its addenda, the record of the sequence, the records of the
cycles and the records of the sessions (`handover.json`, `session.json`). It writes nothing, starts nothing, and imports
nothing of the framework, so it reads a campaign of any framework version and an archived one alike (`--campaign DIR`).
It is no part of the host's logic of a campaign (deploy/host/places.py HOST_LOGIC): changing it changes no digest.

What it prints, for the tasks that are closed (`--as-of TASKS`: as it stood when that many were):

1. what was used so far: budget tokens (input + cache creation + output; cache reads are not counted, as on the ledger)
   by role, sessions, episodes, hours;
2. what a completed task cost: over all of them, over the last N (`--every`, 5 unless given) and over the N before;
   and of the Curator's rounds how many sessions and how many corrections of a refused hand-over each took;
3. the sessions of each kind against the two lines a session is stopped at: the tokens it may use (the allowance of its
   kind, as its own record names it) and the wall clock of its role; and the sessions the host stopped;
4. the growth of the largest session of each kind from task to task (a straight line through the largest one of each
   task), and the task at which that line reaches the kind's allowance;
5. the projection to the last task. Typical: every task that is left costs what the last N cost on average, role by
   role. Conservative: every task that is left costs what the costliest of the last N cost, role by role, and each
   role's cost keeps growing by what it grew per task so far (never less than nothing);
6. what is left: of the campaign's own limits (tokens, episodes, hours; "none" where the campaign registered none), of
   the sessions a role may open in a task, of the returns to the Curator;
7. the warnings, and exit status 3 when there is one (0 otherwise):
     - a session of the last N tasks used SHARE_OF_TOKENS of its allowance or SHARE_OF_CLOCK of its wall clock;
     - the host stopped a session of the last N tasks at its allowance or its wall clock;
     - at the growth so far the largest session of a kind reaches its allowance within HORIZON_SNAPSHOTS snapshots
       (that many times N tasks), so that a raise can be written before the task it is needed for is registered;
     - a task of the last N used SHARE_OF_COUNT of the sessions a role may open in a task, or of the returns;
     - the conservative projection is above a limit the campaign registered.

`--of TASKS` projects to that many tasks and not to the number the sequence registered: what a longer campaign would use at
the costs of this one, for a plan made before its launch.

A warning says what the operator can still do; deploy/CAMPAIGN.md ("The forecast, and what can be raised") says how.
The fit of a line through a handful of tasks is rough, and the output says how many tasks each number rests on.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

SHARE_OF_TOKENS = 0.60        # of the allowance of its kind
SHARE_OF_CLOCK = 0.75         # of the wall clock of its role
SHARE_OF_COUNT = 0.75         # of the sessions a role may open in a task, or of the returns to the Curator
HORIZON_SNAPSHOTS = 3         # a line that reaches an allowance within so many snapshots is a warning
STOPPED = ("stopped_at_allowance", "stopped_before_allowance", "timeout")
KINDS = ("actor_new_task", "actor", "actor_adaptation", "actor_correction", "proposer", "curator", "curator_return", "choice")
# The line a kind is stopped at, where the registration names it otherwise than the kind. A session of the Actor that corrects a refused
# hand-over is launched under the allowance `correction` when the registration estimates one (deploy/host/operate.py: `prepare_session`),
# whatever its workspace was told; a correcting session of the Curator, of the Proposer or of a choice runs under the line of its own kind.
LINE_OF = {"actor_correction": "correction"}
CLOCK_OF = {"actor_new_task": "actor", "actor": "actor", "actor_adaptation": "actor", "actor_correction": "actor", "proposer": "proposer", "curator": "curator", "curator_return": "curator", "choice": "choice"}
ROLES = ("actor", "proposer", "curator")
RAISE_TERM = "limits_raised"


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _budget(usage: dict | None) -> int:
    usage = usage or {}
    return int(usage.get("input_tokens") or 0) + int(usage.get("cache_creation_input_tokens") or 0) + int(usage.get("output_tokens") or 0)


def terms_now(registration: Path) -> tuple[dict, list[str]]:
    """The terms of the sequence's registration as they hold now: every number at the largest an addendum raised it to."""
    terms = json.loads(json.dumps(_json(registration)["terms"]))
    names = []
    for path in sorted(registration.parent.glob(registration.stem + ".addendum-*.json")):
        value = (_json(path).get("terms") or {}).get(RAISE_TERM)
        if not isinstance(value, dict):
            continue
        names.append(path.name)
        for group, numbers in value.items():
            for name, number in (numbers or {}).items():
                if group == "limits" and name == "sessions":
                    for role, count in number.items():
                        terms["limits"]["sessions"][role] = max(terms["limits"]["sessions"][role], count)
                elif isinstance(terms.get(group), dict) and name in terms[group]:
                    terms[group][name] = max(terms[group][name], number)
    return terms, names


def kind_of(role: str, handed: dict) -> str:
    scope, trigger = str(handed.get("scope") or ""), handed.get("trigger")
    if trigger == "next_task" or scope.startswith("choice_of_the_next_task"):
        return "choice"
    if role == "curator":
        return "curator_return" if trigger == "verification_results" else "curator"
    if role == "proposer":
        return "proposer"
    if scope.startswith("independent_preparation"):
        return "actor_new_task"
    return "actor_adaptation" if scope.startswith("adaptation_of_a_task_part") else "actor"


def read(campaign: Path) -> dict[str, Any]:
    host = campaign / "run-root" / "host_only"
    found = sorted(host.glob("*/sequence.json"))
    if len(found) != 1:
        raise SystemExit(f"forecast: {campaign} holds {len(found)} sequences (run-root/host_only/*/sequence.json): one is read")
    state = _json(found[0])
    registration = next((path for path in sorted(host.glob("registration-*.json")) if ".addendum-" not in path.name and _json(path).get("dir") == found[0].parent.name), None)
    if registration is None:
        raise SystemExit(f"forecast: no registration of the sequence {found[0].parent.name} in {host}")
    registered = _json(registration)
    if not isinstance(registered.get("terms"), dict):
        raise SystemExit(f"forecast: {registration.name} holds no `terms`: a campaign of its own (framework 0.48.0 and later) is read")
    terms, raised_by = terms_now(registration)
    starts, ends, resets, head, closed = {}, {}, [], {}, None
    for line in (campaign / "ledger.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        what = entry.get("entry")
        if what == "open":
            head = entry
        elif what == "session_start":
            starts[entry["session"]] = entry
        elif what == "session_end":
            kept = ends.setdefault(entry["session"], {"budget": 0, "time": entry.get("time"), "status": entry.get("status")})
            kept["budget"] += int(entry.get("budget_tokens") or 0)
            kept["time"], kept["status"] = entry.get("time"), entry.get("status")
        elif what == "development_reset":
            resets.append(entry.get("time"))
        elif what == "campaign_closed":
            closed = entry
        elif what == "campaign_start":
            head = {**head, "started_at": entry.get("time")}
    of_task: dict[str, tuple[int, str]] = {}
    tasks = []
    for task in state["tasks"]:
        cycle = host / task["cycle_dir"] / "state.json"
        sessions = (_json(cycle).get("sessions") or {}) if cycle.is_file() else {}
        for role, names in sessions.items():
            for name in names:
                of_task[name] = (task["number"], role)
        boundary = task.get("boundary") or None
        tasks.append({"number": task["number"], "name": task["name"], "tag": task["tag"], "closed_at": None if boundary is None else boundary.get("time"),
                      "outcome": None if boundary is None else (boundary.get("outcome") or {}).get("outcome"), "sessions": {role: len(names) for role, names in sessions.items()},
                      "returns": None, "registration": task["registration"]})
        if cycle.is_file():
            tasks[-1]["returns"] = int((_json(cycle).get("curation") or {}).get("returns") or 0)
        own = host / task["registration"]
        if own.is_file():
            limits = _json(own).get("limits") or {}
            tasks[-1]["limits"] = {"sessions": limits.get("sessions"), "returns_to_the_curator": limits.get("returns_to_the_curator")}
            tasks[-1]["allowances"] = _json(own).get("allowances_tokens") or {}
    number_of = {task["name"]: task["number"] for task in tasks}
    sessions, unlinked = [], False
    for folder in sorted((host / "dev").glob("[0-9]*")):
        if not (folder / "handover.json").is_file():
            continue
        handed = _json(folder / "handover.json")
        told = _json(folder / "session.json") if (folder / "session.json").is_file() else {}
        task, role = of_task.get(folder.name, (None, handed.get("role") or told.get("role") or "actor"))
        kind = kind_of(role, handed)
        corrects = bool(handed.get("refusals_told") or handed.get("corrects"))
        told_allowance = handed.get("allowance_tokens")
        if role == "actor" and corrects and kind != "choice" and "correction" in (terms.get("estimates_tokens") or {}):
            kind = "actor_correction"
            own_terms = next((item.get("allowances") for item in tasks if item["number"] == task), None) or terms.get("allowances_tokens") or {}
            told_allowance = own_terms.get("correction") or told_allowance
        if kind == "choice":
            # A choice is counted with the task it follows: so many tasks were learned when it read the campaign.
            after = next((item.get("after") for item in state.get("choices") or () if item.get("session") == folder.name), None)
            task = number_of.get(after) if after else None
        ledger_id = told.get("ledger_session")
        start, end = starts.get(ledger_id) or {}, ends.get(ledger_id) or {}
        # A record that names no session of the ledger (the stand-in of a CPU acceptance leaves such a one) is read by itself: what it
        # says it used, at the time its hand-over was prepared, with no duration.
        own = bool(not ledger_id and told.get("usage"))
        unlinked = unlinked or own
        sessions.append({
            "session": folder.name, "task": task, "role": "curator" if kind == "choice" else role, "kind": kind, "correction": corrects,
            "budget": end.get("budget") if end else _budget(told.get("usage")), "allowance": told_allowance, "status": told.get("status") or end.get("status"),
            "started": start.get("time"), "ended": end.get("time") if end else (handed.get("time") if own else None),
            "seconds": (end["time"] - start["time"]) if start.get("time") and end.get("time") else None, "open": not end and not own,
        })
    numbered = {told_id for folder in (host / "dev").glob("[0-9]*") if (folder / "session.json").is_file() and (told_id := _json(folder / "session.json").get("ledger_session"))}
    # The sessions of the ledger that no record names are counted beside the others, unless a record names none: then they are the same sessions.
    other = [] if unlinked else [{"ledger_session": name, "role": starts.get(name, {}).get("role"), "budget": end["budget"], "ended": end["time"]} for name, end in ends.items() if name not in numbered]
    return {"campaign": head.get("campaign"), "limits": head.get("limits") or {}, "started_at": head.get("started_at"), "closed": closed, "of": int(registered.get("tasks") or len(tasks)), "tasks": tasks,
            "sessions": sessions, "other": other, "resets": resets, "terms": terms, "raised_by": raised_by, "choices": state.get("choices") or [], "registration": registration.name}


def fit(points: list[tuple[float, float]]) -> dict[str, Any] | None:
    """A straight line through the points by least squares: `{"per_task", "at_zero", "points"}`; None with fewer than three points or one task."""
    if len(points) < 3 or len({x for x, _ in points}) < 2:
        return None
    count = len(points)
    mean_x, mean_y = sum(x for x, _ in points) / count, sum(y for _, y in points) / count
    spread = sum((x - mean_x) ** 2 for x, _ in points)
    slope = sum((x - mean_x) * (y - mean_y) for x, y in points) / spread
    return {"per_task": slope, "at_zero": mean_y - slope * mean_x, "points": count}


def forecast(told: dict[str, Any], *, every: int = 5, as_of: int | None = None) -> dict[str, Any]:
    done = [task for task in told["tasks"] if task["closed_at"] is not None]
    if as_of is not None:
        done = [task for task in done if task["number"] <= as_of]
    if not done:
        return {"campaign": told["campaign"], "tasks_closed": 0, "of": told["of"], "warnings": [], "what": "no task is closed yet: nothing is forecast"}
    until = done[-1]["closed_at"] if as_of is not None else math.inf
    numbers = {task["number"] for task in done}
    sessions = [item for item in told["sessions"] if item["ended"] is not None and item["ended"] <= until]
    of_tasks = [item for item in sessions if item["kind"] != "choice" and item["task"] in numbers]
    choices = [item for item in sessions if item["kind"] == "choice"]
    other = [item for item in told["other"] if item["ended"] is not None and item["ended"] <= until]
    spent = sum(item["budget"] for item in sessions) + sum(item["budget"] for item in other)
    closed, left = len(done), told["of"] - len(done)
    recent, before = done[-every:], done[-2 * every:-every]
    by_role = {role: sum(item["budget"] for item in sessions if item["role"] == role) for role in ROLES}

    def cost(task: dict, role: str | None = None) -> int:
        return sum(item["budget"] for item in of_tasks if item["task"] == task["number"] and (role is None or item["role"] == role))

    def window(tasks: list[dict]) -> dict[str, Any] | None:
        if not tasks:
            return None
        costs = [cost(task) for task in tasks]
        return {"tasks": [task["number"] for task in tasks], "mean": sum(costs) / len(costs), "least": min(costs), "most": max(costs),
                "by_role": {role: sum(cost(task, role) for task in tasks) / len(tasks) for role in ROLES}}

    # ---- the Curator's rounds: every Curator session of a task, with the corrections of a refused hand-over among them
    rounds = []
    for task in done:
        own = [item for item in of_tasks if item["task"] == task["number"] and item["role"] == "curator"]
        if own:
            rounds.append({"task": task["number"], "sessions": len(own), "corrections": sum(1 for item in own if item["correction"]), "tokens": sum(item["budget"] for item in own),
                           "returns": sum(1 for item in own if item["kind"] == "curator_return" and not item["correction"])})

    # ---- the sessions of each kind against the lines a session is stopped at
    kinds, warnings = {}, []
    latest = {task["number"] for task in recent}
    for kind in KINDS:
        own = [item for item in sessions if item["kind"] == kind]
        if not own:
            continue
        cap = next((item["allowance"] for item in reversed(own) if item["allowance"]), None) or (told["terms"].get("allowances_tokens") or {}).get(LINE_OF.get(kind, kind))
        next_cap = (told["terms"].get("allowances_tokens") or {}).get(LINE_OF.get(kind, kind)) or cap
        clock = (told["terms"].get("wall_clock_s") or {}).get(CLOCK_OF[kind])
        near = [item for item in own if item["task"] in latest or (kind == "choice" and item["task"] is not None and item["task"] >= min(latest) - 1)]
        largest = max(near, key=lambda item: item["budget"], default=None)
        longest = max((item for item in near if item["seconds"] is not None), key=lambda item: item["seconds"], default=None)
        whole = [item for item in own if not item["correction"] and item["task"] is not None]
        by_task: dict[int, int] = {}
        for item in whole:
            by_task[item["task"]] = max(by_task.get(item["task"], 0), item["budget"])
        line = fit([(float(task), float(size)) for task, size in sorted(by_task.items())])
        reaches = None
        if line is not None and line["per_task"] > 0 and next_cap:
            reaches = (next_cap - line["at_zero"]) / line["per_task"]
        stopped = [item for item in near if item["status"] in STOPPED]
        kinds[kind] = {
            "sessions": len(own), "corrections": sum(1 for item in own if item["correction"]), "allowance_tokens": cap, "allowance_tokens_of_the_next_task": next_cap, "wall_clock_s": clock,
            "largest_of_the_last_tasks": None if largest is None else {"session": largest["session"], "task": largest["task"], "tokens": largest["budget"], "share": None if not largest["allowance"] else largest["budget"] / largest["allowance"]},
            "longest_of_the_last_tasks": None if longest is None else {"session": longest["session"], "task": longest["task"], "seconds": longest["seconds"], "share": None if not clock else longest["seconds"] / clock},
            "mean_of_the_last_tasks": None if not [item for item in near if not item["correction"]] else sum(item["budget"] for item in near if not item["correction"]) / len([item for item in near if not item["correction"]]),
            "stopped_by_the_host": [{"session": item["session"], "task": item["task"], "status": item["status"]} for item in stopped],
            "growth": None if line is None else {"tokens_per_task": line["per_task"], "tasks_it_rests_on": line["points"], "reaches_the_allowance_at_task": reaches},
        }
        share = kinds[kind]["largest_of_the_last_tasks"] and kinds[kind]["largest_of_the_last_tasks"]["share"]
        if share is not None and share >= SHARE_OF_TOKENS:
            warnings.append(f"{kind}: session {largest['session']} (task {largest['task']}) used {largest['budget']:,} tokens, {share:.0%} of its allowance of {largest['allowance']:,}")
        share = kinds[kind]["longest_of_the_last_tasks"] and kinds[kind]["longest_of_the_last_tasks"]["share"]
        if share is not None and share >= SHARE_OF_CLOCK:
            warnings.append(f"{kind}: session {longest['session']} (task {longest['task']}) ran {longest['seconds']:,.0f} s, {share:.0%} of the wall clock of {clock:,} s")
        for item in stopped:
            warnings.append(f"{kind}: the host stopped session {item['session']} (task {item['task']}): {item['status']}")
        if reaches is not None and reaches - closed <= HORIZON_SNAPSHOTS * every:
            warnings.append(f"{kind}: its largest session grows by {line['per_task']:,.0f} tokens a task (a line through {line['points']} tasks) and reaches the allowance of {next_cap:,} at about task "
                            f"{max(reaches, closed):.0f}, within {HORIZON_SNAPSHOTS} snapshots of {every} tasks")

    # ---- what a task may open, against what the last tasks opened
    counts = {}
    for role in ROLES:
        used = max(((task["sessions"].get(role, 0), task) for task in recent), key=lambda pair: pair[0], default=(0, None))
        registered = ((used[1] or {}).get("limits") or {}).get("sessions") or told["terms"]["limits"]["sessions"]
        counts[role] = {"most_in_a_task_of_the_last": used[0], "task": None if used[1] is None else used[1]["number"], "may_open": registered.get(role)}
        if registered.get(role) and used[0] >= SHARE_OF_COUNT * registered[role]:
            warnings.append(f"{role}: task {used[1]['number']} opened {used[0]} of the {registered[role]} sessions the role may open in a task")
    most_returns = max(((task.get("returns") or 0, task) for task in recent), key=lambda pair: pair[0], default=(0, None))
    may_return = ((most_returns[1] or {}).get("limits") or {}).get("returns_to_the_curator") or told["terms"]["limits"].get("returns_to_the_curator")
    counts["returns_to_the_curator"] = {"most_in_a_task_of_the_last": most_returns[0], "task": None if most_returns[1] is None else most_returns[1]["number"], "may_open": may_return}
    if may_return and most_returns[0] >= SHARE_OF_COUNT * may_return:
        warnings.append(f"returns to the Curator: task {most_returns[1]['number']} used {most_returns[0]} of {may_return}")

    # ---- the projection: role by role, and the choices of a next task apart
    typical = conservative = float(spent)
    by = {}
    for role in ROLES:
        costs = [(task["number"], cost(task, role)) for task in done if cost(task, role) > 0]
        near = [size for number, size in costs if number in latest]
        if not near:
            by[role] = {"typical_per_task": 0.0, "conservative_first": 0.0, "growth_per_task": 0.0, "tasks_it_rests_on": 0}
            continue
        line = fit([(float(number), float(size)) for number, size in costs])
        growth = max(0.0, line["per_task"]) if line is not None else 0.0
        by[role] = {"typical_per_task": sum(near) / len(near), "conservative_first": float(max(near)), "growth_per_task": growth, "tasks_it_rests_on": len(costs)}
        typical += left * by[role]["typical_per_task"]
        conservative += left * by[role]["conservative_first"] + growth * left * (left + 1) / 2
    chosen = [item for item in choices if not item["correction"] and item["task"] is not None]
    # A choice is opened after every task but the last two: the last task is taken by rule when one is left.
    choices_left = max(0, (told["of"] - 2) - max((item["task"] for item in chosen), default=0))
    if chosen:
        line = fit([(float(item["task"]), float(item["budget"])) for item in chosen])
        growth = max(0.0, line["per_task"]) if line is not None else 0.0
        last = float(chosen[-1]["budget"])
        by["choice"] = {"typical_per_task": last, "conservative_first": last, "growth_per_task": growth, "tasks_it_rests_on": len(chosen), "choices_left": choices_left}
        typical += choices_left * last
        conservative += choices_left * last + growth * choices_left * (choices_left + 1) / 2
    elapsed = (done[-1]["closed_at"] - told["started_at"]) if told.get("started_at") else None
    episodes = sum(1 for at in told["resets"] if at is not None and at <= (until if as_of is not None else math.inf))
    limits = told["limits"]
    remaining = {"tokens": None if limits.get("tokens") is None else limits["tokens"] - spent, "episodes": None if limits.get("episodes") is None else limits["episodes"] - episodes,
                 "hours": None if limits.get("hours") is None or elapsed is None else limits["hours"] - elapsed / 3600}
    if limits.get("tokens") is not None and conservative > limits["tokens"]:
        warnings.append(f"the conservative projection of {conservative:,.0f} tokens is above the campaign's limit of {limits['tokens']:,}" + (f"; the typical one of {typical:,.0f} is too" if typical > limits["tokens"] else ""))
    hours_per_task = None if elapsed is None else elapsed / 3600 / closed
    if limits.get("hours") is not None and hours_per_task is not None and hours_per_task * told["of"] > limits["hours"]:
        warnings.append(f"at {hours_per_task:.1f} hours a task the campaign takes {hours_per_task * told['of']:,.0f} hours, above its limit of {limits['hours']:,}")
    return {
        "campaign": told["campaign"], "tasks_closed": closed, "of": told["of"], "tasks_left": left, "snapshot_due": closed % every == 0, "every": every, "as_of": as_of,
        "spent": {"budget_tokens": spent, "by_role": by_role, "choices_of_a_next_task": sum(item["budget"] for item in choices), "sessions": len(sessions) + len(other), "not_of_a_numbered_session": sum(item["budget"] for item in other),
                  "episodes": episodes, "hours": None if elapsed is None else elapsed / 3600},
        "per_task": {"all": window(done), "last": window(recent), "before": window(before)},
        "curator_rounds": {"all": rounds, "last": [item for item in rounds if item["task"] in latest]},
        "kinds": kinds, "counts": counts,
        "projection": {"typical": typical, "conservative": conservative, "by": by, "hours_typical": None if hours_per_task is None else hours_per_task * told["of"]},
        "limits_of_the_campaign": limits, "remaining": remaining, "limits_raised_by": told["raised_by"], "terms_of_the_next_task": {key: told["terms"].get(key) for key in ("allowances_tokens", "wall_clock_s")},
        "warnings": warnings,
    }


def _m(value: float | None) -> str:
    return "-" if value is None else f"{value / 1e6:,.2f}M"


def text(found: dict[str, Any]) -> str:
    if not found["tasks_closed"]:
        return f"{found['campaign']}: {found['what']}\n"
    spent, lines = found["spent"], []
    lines.append(f"{found['campaign']}: {found['tasks_closed']} of {found['of']} tasks closed" + (f" (as it stood after task {found['as_of']})" if found["as_of"] else "")
                 + ("" if found["snapshot_due"] else f"  [not at a snapshot of {found['every']} tasks]"))
    lines.append("")
    lines.append("1. Used so far (budget tokens: input + cache creation + output)")
    lines.append(f"   {_m(spent['budget_tokens'])} in {spent['sessions']} sessions: " + ", ".join(f"{role} {_m(spent['by_role'][role])}" for role in ROLES)
                 + f" (of the Curator's, the choices of a next task {_m(spent['choices_of_a_next_task'])}); {spent['episodes']} episodes"
                 + ("" if spent["hours"] is None else f"; {spent['hours']:.1f} hours"))
    lines.append("")
    lines.append("2. What a completed task cost (the sessions of its cycle)")
    for name, label in (("all", "all tasks"), ("last", f"the last {found['every']}"), ("before", f"the {found['every']} before")):
        one = found["per_task"][name]
        if one:
            lines.append(f"   {label:14s} tasks {one['tasks'][0]}-{one['tasks'][-1]}: mean {_m(one['mean'])}, least {_m(one['least'])}, most {_m(one['most'])}; " + ", ".join(f"{role} {_m(one['by_role'][role])}" for role in ROLES))
    rounds = found["curator_rounds"]["last"]
    if rounds:
        lines.append(f"   the Curator's rounds of the last {found['every']}: " + "; ".join(f"task {item['task']}: {item['sessions']} sessions ({item['corrections']} corrections), {_m(item['tokens'])}" for item in rounds))
    lines.append("")
    lines.append("3. Sessions against the lines they are stopped at, and 4. their growth")
    lines.append(f"   {'kind':17s} {'sessions':>8s} {'largest':>9s} {'allowance':>10s} {'share':>6s} {'longest':>8s} {'clock':>7s} {'share':>6s} {'stopped':>7s}  growth of the largest, a task")
    for kind, one in found["kinds"].items():
        largest, longest, growth = one["largest_of_the_last_tasks"], one["longest_of_the_last_tasks"], one["growth"]
        grows = "-" if growth is None else (f"{growth['tokens_per_task'] / 1e3:+,.0f}k over {growth['tasks_it_rests_on']} tasks"
                                            + ("" if growth["reaches_the_allowance_at_task"] is None else f"; reaches {_m(one['allowance_tokens_of_the_next_task'])} at about task {growth['reaches_the_allowance_at_task']:.0f}"))
        lines.append(f"   {kind:17s} {one['sessions']:>8d} {_m(largest and largest['tokens']):>9s} {_m(one['allowance_tokens']):>10s} "
                     f"{'-' if not largest or largest['share'] is None else format(largest['share'], '.0%'):>6s} {'-' if not longest else format(longest['seconds'], ',.0f') + 's':>8s} "
                     f"{'-' if not one['wall_clock_s'] else format(one['wall_clock_s'], ',') + 's':>7s} {'-' if not longest or longest['share'] is None else format(longest['share'], '.0%'):>6s} {len(one['stopped_by_the_host']):>7d}  {grows}")
    lines.append("")
    lines.append(f"5. Projection to the {found['of']} tasks ({found['tasks_left']} left)")
    projection = found["projection"]
    lines.append(f"   typical      {_m(projection['typical'])}: a task that is left costs what the last {found['every']} cost on average, role by role")
    lines.append(f"   conservative {_m(projection['conservative'])}: it costs what the costliest of them cost, and each role's cost keeps growing as it grew so far")
    for role, one in projection["by"].items():
        lines.append(f"     {role:9s} typical {_m(one['typical_per_task'])} each; conservative from {_m(one['conservative_first'])}, growing {one['growth_per_task'] / 1e3:,.0f}k a task ({one['tasks_it_rests_on']} tasks on record)"
                     + (f"; {one['choices_left']} choices left" if "choices_left" in one else ""))
    if projection["hours_typical"] is not None:
        lines.append(f"   at the pace so far the campaign takes {projection['hours_typical']:,.0f} hours in all ({projection['hours_typical'] / 24:.1f} days of running)")
    lines.append("")
    lines.append("6. What is left")
    limits, remaining = found["limits_of_the_campaign"], found["remaining"]
    lines.append("   the campaign's own limits: " + "; ".join(f"{name} " + ("none registered" if limits.get(name) is None else f"{limits[name]:,} ({remaining[name]:,.0f} left)") for name in ("tokens", "episodes", "hours")))
    lines.append("   in a task of the last " + str(found["every"]) + ": " + "; ".join(f"{name} {one['most_in_a_task_of_the_last']} of {one['may_open']}" for name, one in found["counts"].items()))
    if found["limits_raised_by"]:
        lines.append("   raised by: " + ", ".join(found["limits_raised_by"]))
    lines.append("")
    if found["warnings"]:
        lines.append(f"7. WARNINGS ({len(found['warnings'])})")
        lines += [f"   - {line}" for line in found["warnings"]]
        lines.append("   What can still be done: deploy/CAMPAIGN.md, \"The forecast, and what can be raised\".")
    else:
        lines.append("7. No warning.")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(prog="campaign forecast", description=__doc__.split("\n\n")[0])
    parser.add_argument("--campaign", help="the campaign's directory (FRIDAY_CAMPAIGN_DIR unless given)")
    parser.add_argument("--every", type=int, default=5, help="the tasks between two snapshots (5)")
    parser.add_argument("--as-of", type=int, default=None, help="as it stood when so many tasks were closed")
    parser.add_argument("--of", type=int, default=None, help="project to so many tasks, not to the number the sequence registered")
    parser.add_argument("--json", action="store_true")
    options = parser.parse_args()
    campaign = options.campaign or os.environ.get("FRIDAY_CAMPAIGN_DIR")
    if not campaign or not (Path(campaign) / "ledger.jsonl").is_file():
        raise SystemExit("forecast: no campaign (--campaign DIR, or FRIDAY_CAMPAIGN_DIR): a directory with ledger.jsonl and run-root/")
    if options.every < 1:
        raise SystemExit("forecast --every N: at least 1")
    told = read(Path(campaign))
    if options.of is not None:
        if options.of < len(told["tasks"]):
            raise SystemExit(f"forecast --of TASKS: the campaign has {len(told['tasks'])} tasks already")
        told["of"] = options.of
    found = forecast(told, every=options.every, as_of=options.as_of)
    sys.stdout.write(json.dumps(found, indent=1) + "\n" if options.json else text(found))
    return 3 if found["warnings"] else 0


if __name__ == "__main__":
    sys.exit(main())
