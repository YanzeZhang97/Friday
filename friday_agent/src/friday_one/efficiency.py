"""The learning curve of a campaign: what each task cost and what the library was when it began, from the report's own figures.

A curve describes. Whether it falls because of learning is a question for :mod:`friday_one.contrasts`; the table says so."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .accounting import ReuseKind
from .contrasts import PARTS, affectable

BUILDING = "building_the_library"


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _tokens_by_stage(roles: Mapping[str, Any], key: str) -> dict[str, float]:
    told: dict[str, float] = {}
    for role in roles.values():
        for stage, item in ((role or {}).get("by_stage") or {}).items():
            told[stage] = told.get(stage, 0.0) + float(item.get(key) or 0)
    return told


def of_task(item: Mapping[str, Any], *, next_begin: float | None, reuse: Mapping[str, Any] | None) -> dict[str, Any]:
    times, counts, roles, library = item["times"], item["counts"], item["roles"], item["library"]
    partition = times.get("partition") or {}
    by_class = counts["episodes_by_class"]
    budget, full = (sum(float((role or {}).get(key) or 0) for role in roles.values()) for key in ("budget_tokens", "full_tokens"))
    turns = {name: (role or {}).get("turns") for name, role in roles.items()}
    waits = ("gpu_wait", "subscription_hold", "services_hold", "operator_pause", "interruption", "disk_below")
    seconds = {stage: sum(value for name, value in (one.get("elapsed_s") or {}).items() if name not in waits) for stage, one in (partition.get("by_stage") or {}).items()}
    begin = _number(partition.get("begin"))
    before = library.get("size_before") if isinstance(library.get("size_before"), int) else None
    autonomous = (reuse or {}).get(str(ReuseKind.AUTONOMOUS)) or {}
    return {
        "T": item["T"], "task": item["task"], "budget_tokens": budget, "full_tokens": full,
        "budget_tokens_per_turn": {name: (float(role["budget_tokens"]) / role["turns"] if role and role.get("turns") else None) for name, role in roles.items()}, "turns": turns,
        "budget_tokens_by_part": affectable(_tokens_by_stage(roles, "budget_tokens")), "intrinsic_seconds_by_part": affectable(seconds),
        "wall_s": _number(times.get("wall_s")), "intrinsic_s": _number(times.get("intrinsic_s")),
        "selection_to_next_selection_s": next_begin - begin if next_begin is not None and begin is not None else None,
        "to_first_executed_program_s": _number(times.get("to_first_executed_program_s")), "to_first_completed_s": _number(times.get("to_first_completed_s")),
        "to_first_quality_passing_s": _number(times.get("to_first_success_s")), "to_first_accepted_s": _number(times.get("to_first_accepted_s")),
        "episodes_by_class": by_class, "practice_episodes": by_class.get("practice", 0), "revisions": counts.get("revisions"),
        "library_entries_at_the_start": before, "library_entries_after": library.get("size_after"),
        "entries_reused_by_its_own_programs": len(autonomous.get("entries_entered") or ()), "entries_reused_in_a_run_that_met": len(autonomous.get("entries_entered_and_met") or ()),
        "knowledge_coverage": len(autonomous.get("entries_entered") or ()) / before if before else None,
    }


def curve(report: Mapping[str, Any]) -> dict[str, Any]:
    """One row a task, in order, and the account of building the library over the campaign."""
    items = [item for item in report["efficiency"]["per_task"] if item.get("times")]  # a task never opened has no cost
    begins = [_number((item["times"].get("partition") or {}).get("begin")) for item in items]
    by_task = ((report["figures"].get("reuse") or {}).get("by_task")) or {}
    rows = [of_task(item, next_begin=begins[n + 1] if n + 1 < len(items) else None, reuse=by_task.get(item["T"])) for n, item in enumerate(items)]
    return {"tasks": rows, "library_account": account(report, rows)}


def account(report: Mapping[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """What abstraction and verification cost, and what of it was used by a later task's own program.

    ``break_even_tokens_per_reuse``: what one autonomous use of an entry would have to save its task for the library to have paid for
    itself so far. It is a price, not a saving: a saving is a contrast between tasks with and without the library."""
    replacement = (report["figures"].get("reuse") or {}).get("replacement") or {}
    spent = sum(row["budget_tokens_by_part"]["parts"][BUILDING] for row in rows)
    seconds = sum(row["intrinsic_seconds_by_part"]["parts"][BUILDING] for row in rows)
    episodes = sum(row["episodes_by_class"].get("curator", 0) for row in rows)
    entries = max((row["library_entries_after"] or 0 for row in rows), default=0)
    outcomes = replacement.get("by_outcome") or {}
    uses = sum(row["entries_reused_in_a_run_that_met"] for row in rows)
    whole = sum(row["budget_tokens"] for row in rows)
    return {
        "budget_tokens": spent, "share_of_budget_tokens": spent / whole if whole else None, "intrinsic_s": seconds, "episodes": episodes,
        "entries_offered_at_the_end": entries, "budget_tokens_per_entry_offered": spent / entries if entries else None,
        "replacement_experiments": sum(outcomes.values()), "verified": outcomes.get("verified", 0), "working_phase_passed_confirmation_not_run": outcomes.get("awaiting_confirmation", 0),
        "episodes_per_verified_replacement": episodes / outcomes["verified"] if outcomes.get("verified") else None,
        "autonomous_uses_in_a_run_that_met": uses, "break_even_budget_tokens_per_use": spent / uses if uses else None,
        "marginal_by_task": [{"T": row["T"], "budget_tokens": row["budget_tokens_by_part"]["parts"][BUILDING], "episodes": row["episodes_by_class"].get("curator", 0),
                              "entries_added": None if row["library_entries_after"] is None or row["library_entries_at_the_start"] is None else row["library_entries_after"] - row["library_entries_at_the_start"],
                              "uses_by_its_own_programs": row["entries_reused_in_a_run_that_met"]} for row in rows],
    }


def _t(value: float | None, unit: float = 1.0, form: str = ",.0f") -> str:
    return "—" if value is None else format(value / unit, form)


def _waiting(count: int) -> str:
    return f" ({count} more passed {'its' if count == 1 else 'their'} working phase, {'its' if count == 1 else 'their'} confirmation not run)" if count else ""


def lines(told: Mapping[str, Any]) -> list[str]:
    rows = told["tasks"]
    out = ["## Learning curve", "",
           "What each task cost and what the library was when it began. A falling column is not learning by itself: the order of the tasks, their difficulty, the framework and the machine's load change too. "
           "Times are without waits except the first two.", "",
           "| | " + " | ".join(row["T"] for row in rows) + " |", "|---|" + "---|" * len(rows)]

    def row(name: str, get: Any) -> None:
        out.append(f"| {name} | " + " | ".join(get(item) for item in rows) + " |")

    row("from its selection to the next task's (min)", lambda r: _t(r["selection_to_next_selection_s"], 60, ",.1f"))
    row("wall time (min)", lambda r: _t(r["wall_s"], 60, ",.1f"))
    row("intrinsic time (min)", lambda r: _t(r["intrinsic_s"], 60, ",.1f"))
    row("to the first program executed; first completed; first with both principles (min)", lambda r: "; ".join(_t(r[key], 60, ",.1f") for key in ("to_first_executed_program_s", "to_first_completed_s", "to_first_quality_passing_s")))
    waiting = {T: turns for T, turns in (told.get("open_turns") or {}).items() if turns}

    def tokens(r: Mapping[str, Any], key: str, unit: float, form: str = ",.0f") -> str:  # an open turn's tokens are in no record: never a zero
        return _t(r[key], unit, form) if r["T"] not in waiting else f"{_t(r[key], unit, form)} + open" if r[key] else "not recorded yet"

    row("budget tokens (thousand)", lambda r: tokens(r, "budget_tokens", 1e3))
    row("full tokens (million)", lambda r: tokens(r, "full_tokens", 1e6, ",.2f"))
    for part in PARTS:
        row(f"{part.replace('_', ' ')}: budget tokens (thousand); intrinsic min", lambda r, part=part: f"{'not recorded yet' if r['T'] in waiting and not r['budget_tokens_by_part']['parts'][part] else _t(r['budget_tokens_by_part']['parts'][part], 1e3)}; {_t(r['intrinsic_seconds_by_part']['parts'][part], 60, ',.1f')}")
    row("the most a library could save (share of tokens; of time)", lambda r: f"{_t(r['budget_tokens_by_part']['ceiling'], 0.01)} %; {_t(r['intrinsic_seconds_by_part']['ceiling'], 0.01)} %")
    row("practice episodes", lambda r: str(r["practice_episodes"]))
    row("entries offered when it began", lambda r: _t(r["library_entries_at_the_start"]))
    row("of them entered by its own programs; in a run that met", lambda r: f"{r['entries_reused_by_its_own_programs']}; {r['entries_reused_in_a_run_that_met']}")
    one = told["library_account"]
    out += ["", f"The library so far cost {_t(one['budget_tokens'], 1e3)} thousand budget tokens ({_t(one['share_of_budget_tokens'], 0.01, ',.1f')} % of all), {_t(one['intrinsic_s'], 60, ',.1f')} minutes and {one['episodes']} episodes; "
            f"{one['entries_offered_at_the_end']} entries are offered, {one['verified']} of {one['replacement_experiments']} replacement experiments verified{_waiting(one['working_phase_passed_confirmation_not_run'])}. "
            + (f"One use of an entry by a later task's own program would have to save {_t(one['break_even_budget_tokens_per_use'], 1e3)} thousand tokens for this to have paid ({one['autonomous_uses_in_a_run_that_met']} such uses)."
               if one["break_even_budget_tokens_per_use"] is not None else "No later task's own program has used an entry in a run that met: nothing is paid back yet.")]
    if waiting:
        out += ["", "Without an end so far: " + "; ".join(f"{T} {', '.join(turns)}" for T, turns in waiting.items()) + ". What such a turn uses is in no record until it ends, so every token figure of its task, and every share of tokens, leaves it out."]
    return out + [""]
