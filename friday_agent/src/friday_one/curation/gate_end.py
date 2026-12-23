"""When a phase of a gate is decided before its last start, and what is then not run (Friday 1.0.1, an option).

A phase is the starts of one copy in the Host's order. 1.0 runs every start of every phase of every copy. Two things
about its own rule say when the rest of them can change nothing:

* **A failed start decides its phase.** :func:`friday_one.curation.gate.phase_verdict` gives ``failed``, with the code of the
  first failed start in order, as soon as there is one, whatever the other starts give. A phase that ends there has the
  verdict, the code and the outcome it would have had. Nothing else is decided early: ``verified`` needs every start,
  and a start that is open or insufficient leaves its phase free to fail. No phase ends at one.
* **After a failed source copy no other copy of the call can count.** A version is published by the passed gate of its source
  copy and by nothing else, and the repairs are counted on that gate alone.

``curator.gate_end`` says what follows from it, each value with what the one before it does:

``all``            nothing (1.0).
``source_failed``  the source copy goes first, and where its phase failed the other copies' phases are not started.
``raised``         a working phase ends at a failed start whose valid runs, two at least, raised the same exception
                   (:func:`friday_one.curation.run_facts.same_raises`).
``failed``         a phase ends at its first failed start.

**Held-back starts tell counts, never a cause.** Under ``raised`` no held-back phase ends early: that starts of one were not
run would say of the failed start before them that its runs raised the same. Under ``failed`` one does, and what is told
then, how many starts were not run, says how many came before the failed one and not which it was or why.

The repeat of a run that did not meet is made under every value: a start is not failed before it.

**A start that was not run is untested.** It has no run, no reading and no row, and it is none of preserved, lost and
insufficient. The experiment says which they are (``readings.ended_early``), so that a count of its lost starts is read as
"at least". A held-back start that was not run is not spent. A copy that was not started has a record of its own
(``readings.phase`` ``not_started``, :data:`WORD`) without a run, an attempt or an outcome; it is owed nothing, and is
gated with the version whose source copy passes.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from friday_one.curation import call_check, run_facts

ALL, SOURCE_FAILED, RAISED, FAILED = "all", "source_failed", "raised", "failed"
VALUES = (ALL, SOURCE_FAILED, RAISED, FAILED)  # of ``curator.gate_end``
OPTION, CAUSE = "curator.gate_end", "curator.failure_cause"
WORKING = "working"  # the phase whose starts a session is told of one by one
WORD = SOURCE_FAILED  # ``readings.not_started.phase`` of a copy that was not started for it
NOT_OWED = "not_owed"  # its ``readings.verdict``

# What a session reads of it; the sentences of the tools stand in :mod:`friday_one.curation.told`.
DECIDED = "A failed start decides its phase. The starts after it were not run, and nothing is known of them."
NOT_STARTED = "not started: the source copy failed"
WHY_NOT = "No run of this copy could count while the source copy of the same version has not passed. It is gated with the version whose source copy passes."


def problems(raw: Any) -> list[str]:
    """What keeps ``curator.gate_end`` of a campaign.json from standing with the other options (called by ``config.problems``):
    an early end tells its cause, so a value by which a phase ends early needs the option that tells causes."""
    from friday_one import methods

    section = raw.get(methods.SECTION) if isinstance(raw, Mapping) and isinstance(raw.get(methods.SECTION), Mapping) else {}
    options = methods.declared()
    told = {name: section.get(name, options[name].default) for name in (OPTION, CAUSE)}
    if told[OPTION] in (RAISED, FAILED) and told[CAUSE] == options[CAUSE].default:
        return [f"`methods.{OPTION}` is `{told[OPTION]}`, by which a phase ends at a failed start: set `methods.{CAUSE}` to `told`, so that what ended it is told"]
    return []


def source_first(rule: str, subjects: Sequence[Any]) -> list[Any]:
    """The copies in the order they are run: as given under ``all``, else the source copy before the others."""
    return list(subjects) if rule == ALL else sorted(subjects, key=lambda item: not item.source)


def ends(rule: str, name: str, settled: tuple[str, str], runs: Sequence[str], facts: Mapping[str, Mapping[str, Any]]) -> bool:
    """Whether the phase ``name`` ends at a start that settled so (:func:`friday_one.curation.gate.settle`). ``runs``: the start's runs; ``facts``:
    by run, of the valid ones (:mod:`friday_one.curation.run_facts`)."""
    if settled[0] != "failed":
        return False
    return rule == FAILED or rule == RAISED and name == WORKING and run_facts.same_raises([facts[run].get("signature") or {} for run in runs if run in facts])


def phase(rule: str, name: str, starts: Sequence[Any], read: Callable[[Any], Any], *, settle: Callable[[Any], tuple[str, str]], facts: Mapping[str, Mapping[str, Any]],
          key: Callable[[Any], str], readings: list[Any]) -> dict[str, Any] | None:
    """Read the starts of a phase in their order into ``readings`` until it ends, and what the record says of an early end:
    ``{rule, phase, at_start, not_run}``; None where every start was read. What ``read`` raises (no episode left) passes through."""
    for n, start in enumerate(starts, 1):
        readings.append(read(start))
        if n < len(starts) and ends(rule, name, settle(readings[-1]), readings[-1].runs, facts):
            return {"rule": rule, "phase": name, "at_start": key(start), "not_run": [key(item) for item in starts[n:]]}
    return None


def told(ended: Mapping[str, Any]) -> dict[str, Any]:
    """What a session is told of a working phase that ended early."""
    return {"at_start": ended["at_start"], "starts_not_run": len(ended["not_run"]), "why": DECIDED}


def unspent(record: Mapping[str, Any]) -> set[str]:
    """The held-back starts of an experiment of which no run was started, because its confirmation ended before them."""
    ended = (record.get("readings") or {}).get("ended_early") or {}
    return set(ended["not_run"]) if ended.get("phase") == "confirmation" else set()


def not_owed(source: str, round_: str | None) -> dict[str, Any]:
    """What the record of a copy says that was not started because the gate ``source`` of the source copy failed."""
    return {"verdict": NOT_OWED, "insufficient": None, "failure": None, "not_started": {"phase": WORD, "experiment": source, "round": round_}}


def outcome_told(record: Mapping[str, Any]) -> str:
    """The outcome of an experiment as a round's own count names it; of a copy an option kept from running, that word."""
    word = why_not_run(record)
    return str(record.get("outcome")) if word is None else f"not_started:{word}"


def why_not_run(record: Mapping[str, Any]) -> str | None:
    """Of a copy an option kept from running, the option's word for it (:data:`WORD`, :data:`friday_one.curation.call_check.WORD`).
    None for every other record, a gate the round could not pay for among them."""
    later = (record.get("readings") or {}).get("not_started")
    word = later.get("phase") if isinstance(later, Mapping) else None
    return word if word in (WORD, call_check.WORD) else None
