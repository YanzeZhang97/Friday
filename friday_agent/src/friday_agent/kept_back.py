"""A Curator may keep the library as it was once the runs of its verification are back (framework 0.49.0).

The user's instruction of 2026-12-10 (PROJECT.md D126): "Let the Curator retain the current library after active
verification. Your task-5 CPU example showed why this matters: the original succeeded, the adapted copy failed, and
the host recorded `check_failed`, but the return path still released the candidate. Give the Curator the option to
keep the prior library after seeing that result. Preserve the candidate, the failed check and its reason for later
review. Where the evidence supports a narrower scope, the Curator can record that scope. Keep the existing route for
compatible candidates whose behavior has yet to be tested."

What stood before. In a cycle of the fourth and of the fifth version of the cycle's harness the package a Curator
handed over becomes the next version of the library when the verification of its round is closed, each entry with
the evidence the host records, a failed check included ("No run decides that"). A hand-over that follows the runs
could not say ``retain``: the candidates of a round are frozen with the names of their code, the host read those
names from the published version when the decision was ``retain``, and refused the hand-over because the published
version does not hold them. So the one thing a Curator could do with a candidate whose check had failed was to
release it.

What a cycle does where its registration says so (:data:`TERM`). The hand-over that states the outcome of a round's
verification may say ``"decision": "retain"`` with any outcome but ``defect``. The library then stays at the version
it had before the round, and nothing of the package becomes a version. The host records what the matched runs show
of the item exactly as it does for a package that is released, with the code as it was tested; and it keeps, with
every candidate of the round that has code: the label and the digest of the package as it was tested (the package is
registered under that label and stays on the host), the check that failed with the host's reading of it, and the
Curator's reason (``kept_back.why``) and, where the records support one, the narrower scope it recorded
(``kept_back.scope`` with ``kept_back.records``). A candidate that was kept back names no code of the library from
then on: no version holds it and no session that prepares a task is given it. ``frontier.md`` tells what is recorded
of it to the sessions that are given the frontier (a later Curator; the session that chooses the next task, unless
the registration keeps candidates without code out of its frontier). The code itself stays on the host: it is in no
later workspace, and this module opens no route of its own by which a later session takes it up again.

What is unchanged. Without ``retain`` everything is as it was: the package becomes the next version with the
evidence the host records, and a candidate for which no active verification was asked is offered as before
(``unverified``, with the check of names of :mod:`friday_agent.compatibility` where that is registered). The outcome
``defect`` is repaired as before, and the results of the runs of a repair are not returned to the Curator: after a
repair the package is offered by the registered rule, whatever those runs show. A round that is closed with
``retain`` verifies no second item of its ranking. A cycle that does not name the term is what it was.

Framework 0.50.0 (PROJECT.md D127; :mod:`friday_agent.repair_fallback`). Where a registration also names
``keep_if_repair_fails``, the hand-over that makes the repair may say that the library is kept as it was if the
repair still fails. A round that is closed by that word is kept here in the same form, with what is the repair's
beside it (``after_a_repair``), and ``frontier.md`` tells it with the same lines and one more.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

TERM = "keep_after_verification"      # the key of a registration under which the hand-over that states an outcome may keep the library as it was
FIELD = "kept_back"
RULE = "friday_agent.kept_back: the hand-over that states the outcome of a round's verification says `retain`, and the library stays at the version it had before the round"

# The item of a Curator's task on what the library holds next, as the fourth version tells it, and as it is told with this term.
DECISION_OLD = (
    "3. **What the library holds next.** When the verification of this round is closed, your package becomes the next\n"
    "   version of the library as you last handed it over. No run decides that: an entry is offered, and a task uses it\n"
    "   only when its own session chooses to.\n"
)
DECISION_NEW = (
    "3. **What the library holds next.** When the verification of this round is closed, your package becomes the next\n"
    "   version of the library as you last handed it over, unless you keep the library as it was: the hand-over that\n"
    "   states the outcome of the verification may say `retain` (\"Keeping the library as it was\", above). No run decides\n"
    "   either: the decision is yours, and you make it with the results of the runs before you. An entry that is offered\n"
    "   is used by a task only when its own session chooses to.\n"
)
# Put after the last of the outcomes a return may state.
OUTCOMES_MARK = (
    "- `no_supported_repair`: the check failed and the records support no specific fix. The second item of your ranking\n"
    "  may then be verified in the same way, in a session of yours that is opened for it.\n"
)
KEEPING = (
    "\n**Keeping the library as it was.** With any outcome but `defect`, the hand-over that states the outcome may say\n"
    '`"decision": "retain"`. The library then stays at the version it had before this round, and no version is made of\n'
    "your package. Nothing is lost by it: the package as it was tested, the runs of its checks, what the host records of the\n"
    "item from them (a check that failed included) and your reason stay on the host's record with the candidate, for a\n"
    "later review. `frontier.md` tells a later session of yours what is recorded of it; its code stays with the host, and\n"
    "no session that prepares a task is given a candidate that was kept back. With `retain` such a hand-over also carries\n"
    '`"' + FIELD + '": {"why": why the library is better left as it was, in a sentence or two, "scope": the narrower scope\n'
    "the records support for the item, in a sentence a later review can act on (left out where they support none),\n"
    '"records": [the runs you were given that show it]}`. It states its outcome and its readings like any other;\n'
    "`/work/out/package/` is not read, `entries` and `scopes` are empty, and it asks for no run and no repair. The round is\n"
    "closed with it: the second item of your ranking is not verified in this round. Without `retain` everything is as it\n"
    "is told below: your package becomes the next version, each entry with the evidence the host records.\n"
)


def curator_text(text: str) -> str:
    """A Curator's task with what a hand-over that states an outcome may decide of the library, in the two places that tell it."""
    for old, what in ((DECISION_OLD, "the item on what the library holds next"), (OUTCOMES_MARK, "the last of the outcomes a return states")):
        if text.count(old) != 1:
            raise ValueError(f"a cycle in which the library may be kept after a verification changes {what}, which the text holds {text.count(old)} times")
    return text.replace(DECISION_OLD, DECISION_NEW).replace(OUTCOMES_MARK, OUTCOMES_MARK + KEEPING)


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def refusals(handed: Any, *, keeps: bool, records: Sequence[str], asks: bool = False) -> list[str]:
    """Why a hand-over cannot keep the library as it was, as texts about its file; empty when it can, and when it does not try to.

    ``keeps``: the hand-over follows the runs of the round's verification, a package was tested in it, and its
    decision is ``retain``. ``records``: the runs the session was given. ``asks``: the hand-over carries the one
    request of the task to the Proposer, and states no outcome yet.
    """
    if not isinstance(handed, Mapping):
        return []
    told = handed.get(FIELD)
    if not keeps:
        return [f'`{FIELD}` goes with `"decision": "retain"` in the hand-over that states the outcome of a verification: this hand-over keeps nothing back'] if told is not None else []
    if asks:
        return ['a hand-over that carries the request to the Proposer does not decide yet what the library holds: say `"decision": "retain"` in the hand-over that states the outcome']
    found = []
    if handed.get("outcome") == "defect" or handed.get("repair") is not None:
        found.append("to keep the library as it was goes with an outcome other than `defect` and with no `repair`: a defect is repaired, and the results of the runs of a repair are not returned to you")
    if handed.get("entries"):
        found.append('with `"decision": "retain"` nothing of the package becomes a version: `entries` is empty')
    if not isinstance(told, Mapping) or not _text(told.get("why")):
        return [*found, f'`{FIELD}` is `{{"why": why the library is better left as it was, "scope": the narrower scope the records support (may be left out), "records": [runs you were given]}}`, and `why` is a text that says something']
    named = told.get("records", [])
    if not isinstance(named, list) or not all(isinstance(run, str) for run in named):
        found.append(f"`{FIELD}.records` is a list of the names of runs you were given")
    else:
        found += [f"`{FIELD}.records` names `{run}`, which is no run you were given" for run in named if run not in records]
    if "scope" in told and told["scope"] is not None:
        if not _text(told["scope"]):
            found.append(f"`{FIELD}.scope`, when given, is a text that says something")
        elif not (isinstance(named, list) and named):
            found.append(f"`{FIELD}.scope` says what the records support: `{FIELD}.records` names at least one run you were given that shows it")
    return found


def record(*, task: str, session: str, library: str, package: str, snapshot_sha256: str, tested_in: str, item: str | None, handed: Mapping[str, Any], at: float) -> dict[str, Any]:
    """What the host keeps of a round that was closed with the library as it was: by whom, with which package, and the Curator's reason and scope."""
    told = handed.get(FIELD) or {}
    return {"task": task, "session": session, "at": at, "library_kept": library, "package": package, "package_snapshot_sha256": snapshot_sha256, "package_handed_over_in": tested_in,
            "item_verified": item, "outcome_stated": handed.get("outcome"), "why": told.get("why"), "scope": told.get("scope"), "records": list(told.get("records") or ()), "rule": RULE}


def entry_record(kept: Mapping[str, Any], *, callable_name: str, is_a: str, file: str, implementation_sha256: str, depends_on: Sequence[str], verified: bool, evidence: Mapping[str, str],
                 failed: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """What one candidate of the round keeps of it on the frontier: its code as it was tested, whether it was the item verified, and the checks that failed."""
    return {**kept, "callable": callable_name, "is": is_a, "file": file, "implementation_sha256": implementation_sha256, "depends_on": list(depends_on), "the_item_verified": verified,
            "evidence": dict(evidence), "checks_failed": [dict(item) for item in failed]}


def frontier_lines(entry: Mapping[str, Any]) -> list[str]:
    """The lines of ``frontier.md`` that tell a candidate that was kept back: where its code is, why the library stayed as it was, and what failed."""
    kept = entry[FIELD]
    lines = [f"- kept back after the verification of the round of `{kept['task']}` (session {kept['session']}): the library stayed at {kept['library_kept']}, and no version of the library holds this candidate. "
             f"Its code is `{kept['callable']}` ({kept['is']}, `{kept['file']}`), version `{str(kept['implementation_sha256'])[:12]}`, in the package `{kept['package']}` as it was tested, which the host keeps; "
             "no session that prepares a task is given it."]
    lines.append("  - " + ("it was the item verified in that round" if kept.get("the_item_verified") else "it was not the item verified in that round: it was kept back with the package that held it")
                 + (f"; the outcome its session stated: {kept['outcome_stated']}" if kept.get("outcome_stated") and kept.get("the_item_verified") else "") + ".")
    for failed in kept.get("checks_failed") or ():
        lines.append(f"  - the check that failed: `{failed.get('check')}`, from the start `{failed.get('start')}` of `{failed.get('task')}`: {failed.get('why')} "
                     f"(the program's run `{failed.get('original')}`, the copy's run `{failed.get('copy')}`"
                     + (f"; the copy's run before the repair `{failed['copy_before_the_repair']}`" if failed.get("copy_before_the_repair") else "") + ").")
    if kept.get("after_a_repair"):
        # Framework 0.50.0 (PROJECT.md D127): the round was closed with the library as it was because its one repair still failed (:mod:`friday_agent.repair_fallback`).
        from friday_agent import repair_fallback

        lines += repair_fallback.frontier_lines(kept)
    lines.append(f"  - why the library was left as it was, in the words of that session: {kept['why']}")
    if kept.get("scope") and kept.get("the_item_verified"):
        lines.append(f"  - the narrower scope that session recorded for it: {kept['scope']} (the records it rests on: {', '.join(f'`{run}`' for run in kept.get('records') or ()) or 'none'})")
    return lines
