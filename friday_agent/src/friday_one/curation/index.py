"""The Host's index of ready items and of zero-token sweeps, read from the record only; and the worklist's plain order.

Design: ``C2-curator-algorithm.md`` §4.3; ``FRIDAY-1.0-DESIGN.md`` §8 ("Order of tests: shown, not enforced"). The same
formula for every kind of item; it reads no self-reported number. For an entry version ``e``::

    use_rate(e)  = (tasks since publication that entered e + 1) / (tasks since publication + 2)
    exposure(e)  = use_rate(e) × own_lines(e)          # lines of its closure not shared with another verified entry
    uncertain(e) = 1 / (n(e) + 2) × (2 if e has a one-sided condition or an open conflict else 1)
                   # n = distinct (task, start) pairs with a "+" or "−" row of a claim rule V reads, from a frozen program or a copy

    sweep index of (program P, start s) = Σ exposure(e) × uncertain(e)  over entries e that P executes and that have no row for (task(P), s)

    index of a ready item h = prior_use × lines_of_anchored_units(h) × 1/2 ÷ number_of_programs_to_adapt(h)
    prior_use = mean use_rate over published entries of this campaign, 0.5 before any

The two lists (token-costing items, zero-token sweeps) are never merged.

**Host-only in rc1** (design §15, amendment on the order of tests): no number of this module reaches a session. The
index ranks by anchored lines, so a whole skill would always outrank a component of the same code. The worklist lists
ready items by :func:`stated_items` instead: in the order they were stated, each with plain facts from the record
(:data:`STATED_FIELDS`: lines, tasks anchored, programs to adapt, runs observed) and no composite number.
:func:`ready_items` keeps the index order for the metrics, which compare it after the run with the order the
Curator took.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from . import conflicts, states
from . import store as st

# What units share (Friday 1.0.1): read from here too. Nothing of it is an order, so what is said above of this module's numbers is not of these.
from .structure import families as families
from .structure import family_of as family_of
from .structure import generalise as generalise
from .structure import skeleton as skeleton

RULE_V_CLAIMS = ("met_with", "selected", "effect(", "condition(", "replaces(")


def _published_in(version: Mapping[str, Any]) -> str | None:
    return version.get("published_at")


def use_rate(store: st.Store, eid: str, version: str | None = None) -> float | None:
    """``(tasks since publication that entered e + 1) / (tasks since publication + 2)``; None for a version never published."""
    record = store.version(eid, version) if version else store.current_version(eid)
    if record is None or not _published_in(record):
        return None
    tasks = store.tasks()
    # published before any task's round began (the Host's own round): every task is since
    at = -1 if record["published_at"] == st.ROUND_HOST else store.task_index(record["published_at"])
    since = [task for task in tasks if store.task_index(task) > at]
    entered = {row["task"] for row in store.rows(eid, record["version"], claim="executes") if row["polarity"] == "+" and row["task"] in since}
    return (len(entered) + 1) / (len(since) + 2)


def prior_use(store: st.Store) -> float:
    rates = [rate for rate in (use_rate(store, entry["id"]) for entry in store.entries()) if rate is not None]
    return sum(rates) / len(rates) if rates else 0.5


def own_lines(store: st.Store, eid: str, version: str | None = None) -> int:
    """Lines of the version's closure that are not in the closure of another verified entry (by function name and source digest)."""
    record = store.version(eid, version) if version else store.current_version(eid)
    if record is None:
        return 0
    shared: set[tuple[str, str]] = set()
    for other in store.entries():
        if other["id"] == eid or (other.get("state") or {}).get("state") not in (*states.VERIFIED, "revised"):
            continue
        current = store.current_version(other["id"])
        if current is not None:
            shared |= set(current["functions"].items())
    lines = record.get("function_lines") or {}
    if not lines:
        return int(record.get("lines") or 0)
    return sum(int(count) for name, count in lines.items() if (name, record["functions"].get(name)) not in shared)


def observations(store: st.Store, eid: str, version: str) -> int:
    """``n(e)``: distinct (task, start) pairs with a ``+`` or ``−`` row of a claim rule V reads, from a frozen program or a copy."""
    marks = store.marks()
    pairs = set()
    for row in store.rows(eid, version):
        if row["program_role"] not in st.COUNTED_ROLES or not row["claim"].startswith(RULE_V_CLAIMS) or row.get("reading", "reading") != "reading":
            continue
        if store.effective_polarity(row, marks) in ("+", "-"):
            pairs.add((row["task"], row.get("start")))
    return len(pairs)


def one_sided(store: st.Store, eid: str, version: str) -> bool:
    """A condition that, in every listed evaluation of this version, said one thing only (``holds`` or ``fails``)."""
    told: dict[str, dict[str, int]] = {}
    for row in store.rows(eid, version):
        if row.get("reading") == "evaluations" and row["claim"].startswith("condition("):
            counts = told.setdefault(row["claim"], {"holds": 0, "fails": 0})
            for key in counts:
                counts[key] += int((row.get("detail") or {}).get(key, 0))
    return any((counts["holds"] > 0) != (counts["fails"] > 0) for counts in told.values())


def exposure(store: st.Store, eid: str, version: str | None = None) -> float:
    rate = use_rate(store, eid, version)
    return 0.0 if rate is None else rate * own_lines(store, eid, version)


def uncertain(store: st.Store, eid: str, version: str | None = None) -> float:
    record = store.version(eid, version) if version else store.current_version(eid)
    if record is None:
        return 0.0
    doubled = one_sided(store, eid, record["version"]) or bool(conflicts.open_conflicts(store, eid, record["version"]))
    return (2.0 if doubled else 1.0) / (observations(store, eid, record["version"]) + 2)


def sweep_index(store: st.Store, program: str, task: str, start: str) -> float:
    """``Σ exposure(e) × uncertain(e)`` over published entry versions that ``program`` executes and that have no row for ``(task, start)``."""
    total = 0.0
    for entry in store.entries():
        record = store.current_version(entry["id"])
        if record is None or record["status"] != "published":
            continue
        rows = store.rows(entry["id"], record["version"])
        if not any(row.get("program") == program and row["claim"] == "executes" and row["polarity"] == "+" for row in rows):
            continue
        if any(row["task"] == task and row.get("start") == start for row in rows):
            continue
        total += exposure(store, entry["id"], record["version"]) * uncertain(store, entry["id"], record["version"])
    return total


def sweeps(store: st.Store, programs: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The zero-token sweeps in index order. ``programs``: program id -> ``{"task", "starts": [unused starts]}`` (frozen
    programs and copies, with the starts not yet on record for them). A pair whose index is 0 is not listed."""
    found = []
    for program, told in programs.items():
        for start in told.get("starts") or ():
            value = sweep_index(store, program, told["task"], start)
            if value > 0:
                found.append({"program": program, "task": told["task"], "start": start, "index": round(value, 6)})
    return sorted(found, key=lambda item: (-item["index"], store.task_index(item["task"]), item["program"], item["start"]))


def _anchors_of(store: st.Store, item: Mapping[str, Any], kind: str) -> list[str]:
    if kind == "hypothesis":
        return list(item.get("anchors") or ())
    anchors: list[str] = []
    for version in item["versions"]:
        lifted = (version.get("from") or {}).get("lifted_from")
        if isinstance(lifted, str) and lifted not in anchors:
            anchors.append(lifted)
    if item.get("hypothesis"):
        try:
            anchors += [ref for ref in store.hypothesis(item["hypothesis"])["anchors"] if ref not in anchors]
        except KeyError:
            pass
    return anchors


def item_index(store: st.Store, item: Mapping[str, Any], kind: str, *, prior: float | None = None) -> dict[str, Any]:
    """The index of one ready item (a hypothesis, or a draft entry): the same formula for every kind."""
    anchors = _anchors_of(store, item, kind)
    lines = 0
    for ref in anchors:
        try:
            lines += int(store.unit(ref)["lines"])
        except KeyError:
            continue
    if not anchors and kind == "entry":
        current = store.current_version(item["id"])
        lines = int((current or {}).get("lines") or 0)
    tasks = sorted({ref.rpartition(":")[0] for ref in anchors}, key=store.task_index)
    programs = max(1, len(tasks))
    use = prior_use(store) if prior is None else prior
    return {"item": item["id"], "kind": kind, "item_kind": item["kind"], "index": round(use * lines * 0.5 / programs, 6), "lines": lines,
            "recurrence": len(tasks), "tasks": tasks, "programs_to_adapt": None if item["kind"] == st.ON_CLAIMS else len(tasks), "prior_use": round(use, 6)}


def ready_items(store: st.Store, derived: Sequence[states.Derived] | None = None) -> list[dict[str, Any]]:
    """Ready items the Curator stated (hypotheses whose needs are met, draft entries whose gate has not run or has a
    repair left), each with its index, in index order (ties in task order, then by id). Host-only: never shown to a
    session (the metrics read it after the run)."""
    derived = list(derived) if derived is not None else states.derive_all(store, write=False)
    prior = prior_use(store)
    found = []
    for told in derived:
        if told.state != "ready":
            continue
        if told.kind == "hypothesis":
            found.append({**item_index(store, store.hypothesis(told.item), "hypothesis", prior=prior), "reason": told.reason})
        elif told.kind == "entry" and told.substate in ("draft", "repair_left"):
            found.append({**item_index(store, store.entry(told.item), "entry", prior=prior), "reason": told.reason})
    return sorted(found, key=lambda item: (-item["index"], store.task_index(item["tasks"][0]) if item["tasks"] else 0, item["item"]))


STATED_FIELDS = ("item", "kind", "item_kind", "lines", "tasks", "programs_to_adapt", "runs_observed", "reason")
"""What the worklist shows of a ready item: plain facts from the record, no composite number."""


def stated_order(store: st.Store) -> dict[str, int]:
    """The place of each hypothesis and entry in the order they were stated: the round logs in task order, then the
    Host's own log, one line after another."""
    order: dict[str, int] = {}
    for round_name in [*store.tasks(), st.ROUND_HOST]:
        for line in store.round_log(round_name):
            if line.get("op") in ("state_hypothesis", "create_entry"):
                ident = (line.get("result") or {}).get("id") if isinstance(line.get("result"), Mapping) else None
                if isinstance(ident, str) and ident not in order:
                    order[ident] = len(order)
    return order


def runs_observed(store: st.Store, item: Mapping[str, Any], kind: str) -> int:
    """Distinct runs the record holds of an item: for an entry, runs that entered its current version; for a hypothesis,
    runs that executed one of its anchored units."""
    if kind == "entry":
        current = store.current_version(item["id"])
        if current is None:
            return 0
        return len({row["run"] for row in store.rows(item["id"], current["version"], claim="executes") if row["polarity"] == "+"})
    runs: set[str] = set()
    for ref in _anchors_of(store, item, kind):
        try:
            runs |= set(store.unit(ref).get("executed_in") or ())
        except KeyError:
            continue
    return len(runs)


def stated_items(store: st.Store, derived: Sequence[states.Derived] | None = None) -> list[dict[str, Any]]:
    """The ready items of :func:`ready_items`, in the order they were stated, each with :data:`STATED_FIELDS` only."""
    derived = list(derived) if derived is not None else states.derive_all(store, write=False)
    order = stated_order(store)
    found = []
    for told in derived:
        if told.state != "ready":
            continue
        if told.kind == "hypothesis":
            item, kind = store.hypothesis(told.item), "hypothesis"
        elif told.kind == "entry" and told.substate in ("draft", "repair_left"):
            item, kind = store.entry(told.item), "entry"
        else:
            continue
        facts = item_index(store, item, kind, prior=0.0)
        found.append({"item": item["id"], "kind": kind, "item_kind": item["kind"], "lines": facts["lines"], "tasks": facts["tasks"],
                      "programs_to_adapt": facts["programs_to_adapt"], "runs_observed": runs_observed(store, item, kind), "reason": told.reason})
    return sorted(found, key=lambda item: (order.get(item["item"], len(order)), item["item"]))
