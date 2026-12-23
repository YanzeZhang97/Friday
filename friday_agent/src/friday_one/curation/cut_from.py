"""Which program a stored copy was cut from, and that a copy of another than the task's own is not run (Friday 1.0.1).

A copy is a task's program with an entry in the place of some of its code, and a gate reads it beside the task's program:
a start the program meets and the copy does not is lost by the copy. That holds while both are of one program. A task's program can be
superseded after copies of it were made, by a repair taken after the round (``inquiry.repair: leftover``) or by an adoption
(``transfer.adoption``). A copy made before is then of the program before, and what the later program added reads as lost by
the copy, whatever the entry does. The fault is one-sided: it can refuse an entry and never publish one.

So such a copy is not run: not by a gate, its held-back starts, a try or a question, and a repaired version of its entry is not run again on
it. The call is refused before anything is written or spent, with a sentence that says what to do (:data:`NOT_RUN`). What was run
before the program changed stays as it is. The copy is not paired with the program it was cut from either: the
task no longer has that program, and an entry is verified for the programs that tasks have.

Whether a copy is of the task's program is read as an adoption reads it (:func:`friday_one.transfer.made_from`, there
``stale_base``). One copy cut from the program before is of the task's program all the same: the copy that an adoption put in the
task's place (:func:`friday_one.transfer.is_copy`). It is that program, and run beside it with a later version of its entry it
differs from it in the entry alone; so a new version of an adopted entry is gated on the Host's own source copy, as every version is.
At the defaults no program is ever superseded, and nothing here acts.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from friday_one import transfer

# What a session reads.
NOT_RUN = ("Not run: this copy was cut from a program the task no longer has, and must be made again. `adapt` makes an adapted copy from the program the task has now; "
           "a source copy is the Host's own and is made by `lift` alone, with an entry of its own, of a unit that the program the task has now still defines: "
           "where it defines the unit no longer, a version of this entry that has not passed its gate cannot pass it.")


def superseded(cur: Any, copy: Any) -> bool:
    """Whether ``copy`` (:class:`friday_one.curation.lift.Copy`) was cut from another program than the one its task has now. What no record
    says is not read: a copy without its base, or a program without its identity, runs as in 1.0."""
    now = cur.program(copy.task)
    return (copy.source_bundle is not None and now.bundle is not None and not transfer.made_from(copy.source_bundle, {"bundle_hash": now.bundle})
            and not transfer.is_copy(now, copy))  # the copy that was put in the task's place is the task's program, not a copy of an earlier one


def refuse(cur: Any, subjects: Iterable[Any]) -> None:
    """Refuse the call that would run ``subjects`` (:class:`friday_one.curation.gate.Subject`) when a copy among them is of a program its
    task no longer has; the refusal names each. Nothing ran, and nothing is on record of it."""
    from friday_one.channel import Refusal

    stale = [subject for subject in subjects if superseded(cur, subject.copy)]
    if stale:
        raise Refusal(f"{NOT_RUN} Copies: " + ", ".join(f"{subject.copy_id} of {subject.copy.task}" for subject in stale), spent=False)


def told_with(regression: Mapping[str, Any], stale: Mapping[str, str]) -> dict[str, Any]:
    """``regression``, the answer of :meth:`friday_one.curation.gate.Gate.regress`, with the copies ``stale`` (copy -> its task) that
    the repaired version was not run again on. Where no pair was left for them, this is why, and not that the earlier version met nowhere."""
    if not stale:
        return dict(regression)
    kept = {key: value for key, value in regression.items() if key != "why" or regression.get("pairs") != 0}
    return {**kept, "copies_not_run": [{"copy": ident, "task": task} for ident, task in stale.items()], "why_not_run": NOT_RUN}
