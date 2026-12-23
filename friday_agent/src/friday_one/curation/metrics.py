"""The Curator's metrics, computed by the Host over the store; none is self-reported.

Design: ``FRIDAY-1.0-DESIGN.md`` §11 ("the four facts per entry kept apart; the funnel with reason codes; cost per
verified item by route"), ``C2-curator-algorithm.md`` §7.3, §8 and ``C1-curator-algorithm.md`` §12, §15.3.

- :func:`funnel`: units seen → skills disposed → hypotheses stated → tested → provisional → entered by a later task
  → verified → revised / withdrawn, with a reason code at every exit, so that a zero is legible (each zero of C1
  §15.3 is its own line).
- :func:`four_facts`: per entry, kept apart: admission; replacement verification; runtime invocation; direct planner
  selection.
- :func:`costs`: per provisional and per verified item, by route: tokens, episodes, seconds of the experiments that
  bear on it (paid); the independent route's own evidence costs no token and is counted apart.
- :func:`candidates`: where each candidate stopped (:data:`CANDIDATE_CLASSES`): never discovered, examined and
  rejected, left unverified because the round's episodes ran out (the gate's recorded outcome), unverified for want of
  evidence, never gated, verified.
- :func:`verification_cost`: what verifying an item would still cost in episodes from here, after the originals,
  eligible starts and runs with the entry disabled already on file, against what the round has left.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from . import candidates as stopping
from . import conflicts, gate_end, states
from . import store as st


def funnel(store: st.Store, derived: Sequence[states.Derived] | None = None) -> dict[str, Any]:
    derived = list(derived) if derived is not None else states.derive_all(store, write=False)
    by_kind: dict[str, list[states.Derived]] = {"entry": [], "hypothesis": [], "unit": []}
    for item in derived:
        by_kind[item.kind].append(item)
    units = [store.unit(item.item) for item in by_kind["unit"]]
    skills = [unit for unit in units if unit["kind"] == "skill"]
    disposed = Counter((unit["disposition"] or {}).get("what") for unit in skills if unit.get("disposition"))
    grounds = Counter((unit["disposition"] or {}).get("ground") for unit in skills if (unit.get("disposition") or {}).get("what") == "keep_local")
    on_claims = {item["id"] for item in store.hypotheses() if item["kind"] == st.ON_CLAIMS}  # told apart: what they say no gate tests
    hypotheses = [item for item in by_kind["hypothesis"] if item.item not in on_claims]
    apart = Counter(item.state for item in by_kind["hypothesis"] if item.item in on_claims)
    experiments = store.experiments()
    gates = [item for item in experiments if item["kind"] in ("gate", "adoption") and not ran_nothing(item)]  # a gate refused before it opened ran nothing
    entries = by_kind["entry"]
    classed = candidates(store, derived)["items"]
    entry_state = Counter(item.state for item in entries)
    later = []
    for item in entries:
        entry = store.entry(item.item)
        if item.version and any(row["program_role"] == "own_frozen" and row["task"] not in entry.get("source_tasks", ()) and row["claim"] == "executes"
                                for row in store.rows(entry["id"], item.version)):
            later.append(item.item)
    friction = sorted({event["entry"] for event in store.events() if event["kind"] == "friction"})
    exits = Counter(f"{st.ON_CLAIMS if item.kind == 'hypothesis' and item.item in on_claims else item.kind}:{item.state}:{item.reason}" for item in derived if item.represented_by is None)
    stages = [
        {"stage": "units_seen", "count": len(units), "by_kind": dict(Counter(unit["kind"] for unit in units))},
        {"stage": "skills_disposed", "count": sum(disposed.values()), "of": len(skills), "by_disposition": dict(disposed), "keep_local_by_ground": dict(grounds),
         "exits": {"awaiting_disposition": sum(1 for unit in skills if not unit.get("disposition"))}},
        {"stage": "hypotheses_stated", "count": len(hypotheses), "by_state": dict(Counter(item.state for item in hypotheses)),
         "exits": dict(Counter(item.reason for item in hypotheses if item.state in ("held", "rejected"))), **({"on_claims_by_state": dict(apart)} if apart else {})},
        {"stage": "tested", "count": len(gates), "by_outcome": dict(Counter(gate_reason(item) or "awaiting_final" for item in gates)),
         "insufficient": dict(Counter(str((item.get("readings") or {}).get("insufficient")) for item in gates if (item.get("readings") or {}).get("verdict") == "insufficient")),
         "exits": {what: sum(1 for item in classed if item["kind"] == "entry" and item["class"] == what) for what in ("unverified:budget", "unverified:not_gated")}},
        {"stage": "provisional", "count": entry_state["provisional"], "exits": dict(Counter(item.reason for item in entries if item.state == "provisional"))},
        {"stage": "entered_by_a_later_task", "count": len(later), "friction": len(friction), "dormant": 0},
        {"stage": "verified", "count": entry_state["verified_component"] + entry_state["verified_skill"],
         "component": dict(Counter(item.route for item in entries if item.state == "verified_component")),
         "skill": dict(Counter(item.route for item in entries if item.state == "verified_skill"))},
        {"stage": "revised", "count": sum(1 for item in entries if item.state == "revised" and item.substate != "withdrawn"),
         "withdrawn": sum(1 for item in entries if item.substate == "withdrawn"), "by_substate": dict(Counter(item.substate for item in entries if item.state == "revised"))},
    ]
    zeros = [stage["stage"] for stage in stages if stage["count"] == 0]
    return {"stages": stages, "exits": dict(sorted(exits.items())), "zeros": zeros, "items": len([item for item in derived if item.represented_by is None])}


def four_facts(store: st.Store, eid: str) -> dict[str, Any]:
    """The four facts of one entry, kept apart (C1 §12): admission; replacement verification; runtime invocation; direct planner selection."""
    entry = store.entry(eid)
    history = entry.get("state_history") or []
    rows = store.rows(eid)
    marks = store.marks()
    admission = {
        "offered_provisional": [{"version": item["version"], "round": item["published_at"], "by": item.get("published_by")} for item in entry["versions"] if item.get("published_at")],
        "offered_verified": [{"version": item.get("version"), "round": item["round"], "route": item.get("route")} for item in history if item.get("state") in states.VERIFIED],
        "withdrawn": entry.get("withdrawn"),
    }
    replacement: dict[str, dict[str, int]] = {}
    for row in rows:
        if row["claim"].startswith("replaces("):
            told = replacement.setdefault(row["task"], {"preserved": 0, "improved": 0, "lost": 0, "undetermined": 0, "not_tested": 0})
            told[(row.get("detail") or {}).get("reading", "undetermined")] += 1
    sensitivity = [item["id"] for item in store.experiments() if item["entry"] == eid and item["outcome"] == "failed:G3"]
    invocation: dict[str, dict[str, Any]] = {}
    for row in rows:
        if row["claim"] != "executes" or row["polarity"] != "+":
            continue
        told = invocation.setdefault(row["task"], {"runs_entered": {}, "met": 0})
        told["runs_entered"][row["program_role"]] = told["runs_entered"].get(row["program_role"], 0) + 1
    for row in rows:
        if row["claim"] == "met_with" and store.effective_polarity(row, marks) == "+" and row["task"] in invocation:
            invocation[row["task"]]["met"] += 1
    flags = Counter(event["kind"] for event in store.events() if event.get("entry") == eid and event["kind"] in ("tried_dropped", "kept_unmet", "friction", "challenged"))
    selection: dict[str, dict[str, Any]] = {}
    if entry["kind"] == "skill":
        for row in rows:
            if row["program_role"] not in st.COUNTED_ROLES:
                continue
            if row["claim"] == "selected":
                told = selection.setdefault(row["task"], {"selected_and_executed": 0, "opened_not_entered": 0, "undetermined": 0, "effects": {"+": 0, "-": 0, "0": 0}})
                told[{"+": "selected_and_executed", "-": "opened_not_entered", "0": "undetermined"}[row["polarity"]]] += 1
            elif row["claim"].startswith("effect("):
                told = selection.setdefault(row["task"], {"selected_and_executed": 0, "opened_not_entered": 0, "undetermined": 0, "effects": {"+": 0, "-": 0, "0": 0}})
                told["effects"][store.effective_polarity(row, marks)] += 1
    return {"entry": eid, "name": entry["name"], "kind": entry["kind"], "admission": admission,
            "replacement_verification": {"by_task": replacement, "sensitivity_failures": sensitivity},
            "runtime_invocation": {"by_task": invocation, "flags": dict(flags), "derived_in": sorted({row["task"] for row in rows if row["claim"] == "derived"})},
            "direct_planner_selection": {"by_task": selection, "tasks_selected_and_executed": sorted(task for task, told in selection.items() if told["selected_and_executed"])}}


def costs(store: st.Store, derived: Sequence[states.Derived] | None = None) -> dict[str, Any]:
    """Cost per provisional and per verified item, by route: the experiments of the entry (gates, adoptions, tries,
    regressions, reliance runs), their tokens, episodes and seconds as recorded on them. The independent route's own
    evidence (a later Actor's runs) is free and is counted apart; its reliance run costs episodes.

    The episodes are those of :meth:`Store.experiment_episodes`: right for a store written by 1.0 too, whose gates kept the
    count of their last phase only; ``episodes_notes`` names each record whose own count was another."""
    derived = list(derived) if derived is not None else states.derive_all(store, write=False)
    episodes = store.experiment_episodes()
    items = []
    for item in derived:
        if item.kind != "entry" or item.state not in states.OFFERED:
            continue
        spent = {"tokens": 0, "episodes": 0, "seconds": 0.0}
        experiments = [told for told in store.experiments() if told["entry"] == item.item]
        for told in experiments:
            for key in ("tokens", "seconds"):
                spent[key] += (told.get("costs") or {}).get(key, 0) or 0
            spent["episodes"] += episodes[told["id"]]["episodes"]
        notes = {told["id"]: episodes[told["id"]]["note"] for told in experiments if episodes[told["id"]]["note"]}
        items.append({"entry": item.item, "state": item.state, "route": item.route, **spent, **({"episodes_notes": notes} if notes else {}), "experiments": [told["id"] for told in experiments],
                      "paid": any(told["by"] == "session" for told in experiments)})
    totals: dict[str, dict[str, Any]] = {}
    for told in items:
        key = f"{told['state']}:{told['route'] or '-'}"
        bucket = totals.setdefault(key, {"items": 0, "tokens": 0, "episodes": 0, "seconds": 0.0})
        bucket["items"] += 1
        for field in ("tokens", "episodes", "seconds"):
            bucket[field] += told[field]
    for bucket in totals.values():
        bucket["per_item"] = {field: bucket[field] / bucket["items"] for field in ("tokens", "episodes", "seconds")}
    return {"items": items, "by_state_and_route": totals,
            "independent_route_free_rows": sum(1 for item in derived if item.kind == "entry" and item.route in ("independent", "both"))}


# ----------------------------------------------------------------------------------------- where each candidate stopped
CANDIDATE_CLASSES = ("never_discovered", "examined_rejected", "unverified:budget", "unverified:evidence", "unverified:not_gated", "verified")
"""``never_discovered``: a unit no disposition, hypothesis or entry ever took up; ``examined_rejected``: kept local, a
hypothesis withdrawn, a version rejected, an entry withdrawn; ``unverified:budget``: the last gate of its version was
refused before it opened, or stopped, because the round's episodes ran out (the gate's own record, read as written); ``unverified:evidence``: tested
or waiting, and the record does not yet hold what rule V needs (no second task, runs that settled nothing, a conflict,
a repair left); ``unverified:not_gated``: stated, never gated; ``verified``: verified or revised, not withdrawn. Beside
them, and only where there is one: ``claim`` (:data:`friday_one.curation.store.ON_CLAIMS`), a hypothesis on a condition or an
effect, whatever its state: no gate tests one, so it is no component that nobody tested."""
BUDGET_OUTCOMES = ("insufficient:budget", "not_started:budget")


def ran_nothing(told: Mapping[str, Any]) -> bool:
    """A gate that did not open (``readings.phase`` ``not_started``): the round could not pay for it, or an option kept its copy from running (:func:`friday_one.curation.gate_end.why_not_run`)."""
    return (told.get("readings") or {}).get("phase") == "not_started"


def refused_for_budget(told: Mapping[str, Any]) -> bool:
    """A gate the round could not pay for, refused before it opened."""
    return ran_nothing(told) and gate_end.why_not_run(told) is None


def gate_reason(told: Mapping[str, Any]) -> str | None:
    """The outcome an experiment of the gate records, as the gate wrote it: its stored outcome, or ``insufficient:<why>``
    from ``readings.verdict`` and ``readings.insufficient`` (the gate keeps the stored outcome of evidence that settles
    nothing empty); None while it has neither."""
    if told.get("outcome") is not None:
        return str(told["outcome"])
    readings = told.get("readings") or {}
    if readings.get("verdict") == "insufficient":
        return f"insufficient:{readings.get('insufficient')}"
    return None


def _last_gate(store: st.Store, eid: str, version: str | None) -> dict[str, Any] | None:
    found = [{**told, "reason": gate_reason(told)} for told in store.experiments() if told["kind"] in ("gate", "adoption", "regression") and told["entry"] == eid
             and (version is None or told.get("version") == version)]
    found = [told for told in found if told["reason"] is not None]
    return found[-1] if found else None


def candidates(store: st.Store, derived: Sequence[states.Derived] | None = None) -> dict[str, Any]:
    """Every candidate the record holds, each in one of :data:`CANDIDATE_CLASSES` with its reason: the units no one took
    up, those examined and rejected, the items left unverified because the round's episodes ran out apart from those
    unverified for want of evidence or never gated, and the verified. A unit taken up by a hypothesis or an entry is
    counted once, as that item."""
    derived = list(derived) if derived is not None else states.derive_all(store, write=False)
    items: list[dict[str, Any]] = []
    for told in derived:
        if told.represented_by is not None:
            continue
        reason = told.reason
        if told.kind == "hypothesis" and store.hypothesis(told.item)["kind"] == st.ON_CLAIMS:
            what = st.ON_CLAIMS
        elif told.kind == "unit":
            what = "never_discovered" if told.state == "unexamined" else "examined_rejected" if told.state == "rejected" else "unverified:evidence"
        elif told.state in states.VERIFIED or (told.state == "revised" and told.substate != "withdrawn"):
            what = "verified"
        elif told.state == "rejected" or (told.state == "revised" and told.substate == "withdrawn"):
            what = "examined_rejected"
        elif told.kind == "hypothesis":
            what = "unverified:not_gated" if told.state == "ready" else "unverified:evidence"
        else:
            last = _last_gate(store, told.item, told.version) if told.version else None
            if last is not None and last["reason"] in BUDGET_OUTCOMES:
                what, reason = "unverified:budget", last["reason"]
            elif told.state == "ready" and last is None and told.reason in ("gate_not_run", "no_code", "not_gated"):
                what = "unverified:not_gated"
            else:
                what = "unverified:evidence"
                if last is not None and last["reason"].startswith("insufficient:"):
                    reason = last["reason"]
        items.append({"item": told.item, "kind": told.kind, "class": what, "reason": reason, "state": told.state})
    counts = {name: sum(1 for item in items if item["class"] == name) for name in CANDIDATE_CLASSES}
    if any(item["class"] == st.ON_CLAIMS for item in items):
        counts[st.ON_CLAIMS] = sum(1 for item in items if item["class"] == st.ON_CLAIMS)
    reasons: dict[str, dict[str, int]] = {}
    for item in items:
        bucket = reasons.setdefault(item["class"], {})
        bucket[item["reason"]] = bucket.get(item["reason"], 0) + 1
    never = [item for item in items if item["class"] == "never_discovered"]
    return {"counts": counts, "reasons": reasons, "never_discovered_by_kind": dict(Counter(store.unit(item["item"])["kind"] for item in never)),
            "items": [item for item in items if item["class"] != "never_discovered"],
            "stopped": stopping.told(store, derived)}  # Friday 1.0.1: the six classes read from the records, beside those of 1.0, and what is monitored


# ----------------------------------------------------------------------------------------- what verifying an item still costs
COST_HOW = "Episodes counted with each start run once; a run that does not meet, or is not valid, is run once more and costs one more."


def _known_originals(gate: Any, task: str) -> dict[str, dict[str, Any]]:
    """The gate's readings of the frozen original of ``task`` (every program of the task kept on file)."""
    return gate.kept_originals(task) if hasattr(gate, "kept_originals") else {}


def task_cost(store: st.Store, gate: Any, task: str, *, entry: str | None = None, version: str | None = None, role: str = "source") -> dict[str, Any]:
    """The fewest episodes a gate of ``version`` of ``entry`` on ``task`` still takes from here, after what is on file:
    nothing once it passed; the held-back starts when its working starts passed; else the originals still to run on
    starts with no reading until enough are eligible (the starts already read cost nothing), the working starts, the
    run with the entry disabled (nothing when a valid one of this version on this task is on file) and the held-back
    starts."""
    n_w, n_c = int(gate.params.n_w), int(gate.params.n_c)
    kinds = ("gate",) if role == "source" else ("gate", "adoption")  # another copy of the source's task has an experiment of its own there, and settles nothing of the source copy
    done = [told for told in store.experiments() if told["kind"] in kinds and entry is not None and told["entry"] == entry
            and told.get("version") == version and told["task"] == task]
    if any(told.get("outcome") == "passed" for told in done):
        return {"task": task, "role": role, "phase": "passed", "at_least": 0}
    waiting = [told for told in done if told.get("outcome") is None and (told.get("readings") or {}).get("phase") == "awaiting_final"]
    if waiting:
        held = len((waiting[-1].get("starts") or {}).get("confirmation") or ()) - len(gate.stands(waiting[-1], "confirmation", skill=store.entry(entry)["kind"] == "skill"))
        return {"task": task, "role": role, "phase": "held_back_starts_owed", "confirmation": held, "at_least": held}
    left = gate.goes_on(entry, version, task, kinds=kinds) if entry is not None and version is not None else None
    if left is not None:  # ``curator.rerun`` ``open``: the settled starts stand
        owed = gate.owed_by(left, skill=store.entry(entry)["kind"] == "skill")
        return {"task": task, "role": role, "phase": "open_starts_owed", **owed, "at_least": sum(owed.values())}
    used, _working = gate.earlier(entry, task) if entry is not None else ([], None)
    need = n_w + n_c + len(used)
    known = _known_originals(gate, task)
    on_record = gate.eligible_on_record(task)
    eligible = unread = 0
    for start in gate.order(task):
        key = gate_start_key(start)
        if key in on_record or (known.get(key) or {}).get("met") is True:
            eligible += 1
        elif key not in known:
            unread += 1
    originals = min(max(0, need - eligible), unread)
    disabled_on_file = any(((told.get("readings") or {}).get("sensitivity") or {}).get("met") is not None for told in done)
    disabled = 0 if disabled_on_file else 1
    told = {"task": task, "role": role, "phase": "to_run", "originals": originals, "working": n_w, "disabled": disabled, "confirmation": n_c,
            "at_least": originals + n_w + disabled + n_c, "on_file": {"eligible_starts": min(eligible, need), "disabled_run": disabled_on_file}}
    if need - eligible > unread:
        told["pool_short"] = True
    return told


def gate_start_key(start: Any) -> str:
    from .gate import start_key

    return start_key(start)


NOWHERE_TO_GATE = "no task with an accepted program anchors this item: nothing of it can be gated yet"


def verification_cost(store: st.Store, gate: Any, ref: str, *, tasks: Sequence[str] | None = None) -> dict[str, Any]:
    """What verifying the item ``ref`` (an entry or a hypothesis) would still cost in episodes from here, against what the
    round has left: its source gate and the cheapest second task (a copy on another task, any other task when it has
    none, or the one reliance run the independent route still owes). A tool answer gives it as it is.

    ``tasks``: the tasks a gate can run on, which are those with an accepted program (a copy is made of an accepted
    program only). None: every task of the store, as 1.0 counted, which offered a task that ended without an accepted
    program as a second task although no copy can be made of it (Friday 1.0.1, register C-28)."""
    if gate is None:
        return {"item": ref, "episodes_at_least": None, "round_left": 0, "note": "this round runs no episodes"}
    left, limit = int(gate.allowance.left()), int(gate.allowance.limit)
    tasks = list(store.tasks()) if tasks is None else [task for task in store.tasks() if task in set(tasks)]
    if str(ref).startswith("H"):
        hypothesis = store.hypothesis(ref)
        named = list(dict.fromkeys(str(anchor).rsplit(":", 1)[0] for anchor in hypothesis.get("anchors") or ()))
        anchored = [task for task in named if task in tasks]
        if named and not anchored:
            return {"item": ref, "version": None, "episodes_at_least": None, "source": None, "second_task": None, "second_task_options": 0, "round_left": left,
                    "round_limit": limit, "fits_this_round": False, "how": COST_HOW, "note": NOWHERE_TO_GATE}
        source = anchored[0] if anchored else None
        entry_id, version, others = None, None, [task for task in tasks if task != source]
        skill = hypothesis.get("kind") == "skill"
    else:
        entry = store.entry(ref) if str(ref).startswith("E") else store.entry_by_name(ref)
        if entry is None:
            raise KeyError(ref)
        derived = states.derive_entry(store, entry["id"])
        if derived.state in states.VERIFIED:
            return {"item": entry["id"], "episodes_at_least": 0, "state": derived.state, "round_left": left, "round_limit": limit, "fits_this_round": True}
        current = store.current_version(entry["id"])
        drafts = [item for item in entry["versions"] if item["status"] in ("draft", "published")]
        version = derived.version or (current or {}).get("version") or (drafts[-1]["version"] if drafts else None)
        entry_id, skill = entry["id"], entry["kind"] == "skill"
        source = next((task for task in entry.get("source_tasks") or () if task in tasks), None)  # no gate is owed on a task this campaign does not have,
        if (entry.get("carried") or {}).get("version") == version:  # nor for the code it began with, which is published here (Friday 1.0.1)
            source = None
        copied = [item["task"] for item in entry.get("copies") or () if item["task"] not in (entry.get("source_tasks") or ()) and item["task"] in tasks]
        others = list(dict.fromkeys(copied)) or [task for task in tasks if task not in (entry.get("source_tasks") or ())]
    first = task_cost(store, gate, source, entry=entry_id, version=version) if source else None
    options = [task_cost(store, gate, task, entry=entry_id, version=version, role="second_task") for task in others]
    if entry_id is not None and version is not None and _reliance_owed(store, gate, entry_id, version):
        options.append({"task": None, "role": "second_task", "phase": "reliance_run_owed", "at_least": 1})
    second = min(options, key=lambda item: item["at_least"]) if options else None
    total = (first or {}).get("at_least", 0) + (second or {}).get("at_least", 0)
    return {"item": entry_id or ref, "version": None if version is None else version[:12], "episodes_at_least": total, "source": first, "second_task": second,
            "second_task_options": len(options), "round_left": left, "round_limit": limit, "fits_this_round": gate.fits((first or {}).get("at_least", 0), total, skill=skill, entry=entry_id), "how": COST_HOW}


def _reliance_owed(store: st.Store, gate: Any, eid: str, version: str) -> bool:
    """Whether the round's after-session would make a reliance run for ``version``: the Host's own schedule asked, so that
    a run it cannot make (no draft, no start to rebuild, no final program) is not told as a way to verify it."""
    from . import lift, reliance

    return any(told["status"] == "owed" and told["version"] == version
               for told in reliance.owed(store, n_ind=int(gate.params.n_ind), has_draft=lift.CodeStore(Path(store.dir) / "code").has_draft, entries=[eid]))


RECONSIDERED = ("revised", "withdrawn", "retained")
"""What became, in its round, of a decision the Host brought back: another decision or another version (``revised``), the
entry withdrawn (``withdrawn``), or the decision as it was (``retained``: decided again alike, or nothing written)."""


def round_notes(store: st.Store, name: str, directory: Path | str | None = None) -> list[dict[str, Any]]:
    """The notes of a round's record (:meth:`friday_one.curation.tools.Curation.note`), read from where a round keeps them."""
    return st._read_lines(Path(directory or (Path(store.dir) / "curation")) / f"{str(name).replace('/', '--')}.jsonl")


def reconsidered(store: st.Store, directory: Path | str | None = None) -> list[dict[str, Any]]:
    """What became of each decision a round was given back (``curator.reopen: events``), one line each, in the order of the
    rounds (the PI's fourth addendum, item 7: "why an earlier abstraction decision was retained, revised or withdrawn").

    Made by the Host from two records it keeps anyway, at no cost of a call: the note of what the worklist brought back
    (the event: which record was added) and the round's log of what was written in it. ``subject``: the unit or the entry;
    ``event``: what the Host said of it; ``outcome``: one of :data:`RECONSIDERED`; ``written``: the operations of that
    round on the subject; ``said``: the Curator's own words where an operation took some (the ground of a disposition,
    the reason of a withdrawal), and None where the decision was retained without a word. No session reads this."""
    told: list[dict[str, Any]] = []
    for name in store.tasks():
        log = store.round_log(name)
        for note in round_notes(store, name, directory):
            if note.get("kind") != "reopened":
                continue
            for item in note.get("items") or ():
                unit, entry = item.get("unit"), item.get("entry")
                if unit:
                    written = [line for line in log if line.get("op") == "dispose" and (line.get("args") or {}).get("unit") == unit]
                    last = (written[-1].get("args") or {}) if written else {}
                    outcome = "revised" if last.get("what") not in (None, "keep_local") else "retained"
                    said = " ".join(str(last[key]) for key in ("ground", "why") if last.get(key)) or None
                else:
                    written = [line for line in log if (line.get("args") or {}).get("id") == entry and line.get("by") == "curator"
                               and line.get("op") in ("add_version", "add_scope", "withdraw_scope", "set_contract", "withdraw_entry")]
                    withdrawn = [line for line in written if line["op"] == "withdraw_entry"]
                    outcome = "withdrawn" if withdrawn else "revised" if written else "retained"
                    said = next((str((line.get("args") or {}).get(key)) for line in reversed(written) for key in ("why", "text") if (line.get("args") or {}).get(key)), None)
                told.append({"round": name, "subject": unit or entry, "kind": "unit" if unit else "entry", "event": item.get("why"), "outcome": outcome,
                             "written": [line["op"] if not unit else str((line.get("args") or {}).get("what")) for line in written], "said": said})
    return told


def report(store: st.Store) -> dict[str, Any]:
    """Everything above at once, with the verified counts with and without the independent route (design §8)."""
    derived = states.derive_all(store, write=False)
    return {"funnel": funnel(store, derived), "candidates": candidates(store, derived), "costs": costs(store, derived),
            "counts": {"with_independent": states.counts(store, True), "without_independent": states.counts(store, False)},
            "entries": [four_facts(store, entry["id"]) for entry in store.entries()], "open_conflicts": [event["id"] for event in conflicts.open_events(store, blocking=True)],
            "conflicts_attributed_elsewhere": conflicts.attributed_elsewhere(store)}
