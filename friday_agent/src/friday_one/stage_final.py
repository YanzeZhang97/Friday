"""The final verification: after the last task, each final program linked with the last library and run, at zero tokens
(design §11), and what is on record of each: which program, which library, which code ran.

Every task's final program is linked with the final library (``Ports.bundles.relink``) and run from its registered start,
its ordinary start and the fresh starts no role saw. Two rules:

**One program never stands in the way of the others.** A relink that fails (the framework refuses the linked program; the
Host could not write it) is kept as ``relink_failed`` and tried once more after every other task was evaluated. If it
fails again the task is ``not_relinked``: its row says why, nothing is run in the program's place (an earlier program is
never substituted), and it is neither a success nor a failure of the task: it was not evaluated. A stop, a hold and a halt
still end the walk, as everywhere.

**What ran is said, not inferred.** ``F:T<k>:relink`` holds the compatibility of the program with the final library (a
static reading: it skips no run) and whether the adopted program is a controlled copy the Host made for the curation: none
is by the rules (a copy is evidence about an entry, never a task's answer), and were one ever adopted it would be said
here, in ``F:done`` and in the provenance. ``provenance/final-T<k>.json`` keeps five facts apart: the program as first
authored and accepted, the program adopted, the library released after each task, what changed later in what the program
takes, and what the final evaluation ran.

``library.handed`` (default ``live``): under ``pinned`` a program behind which nothing changed but the numbers of a shared
skill's evidence is run as the bundle it was adopted as, and the record says so and names the numbers
(:mod:`friday_one.curation.relink`).

``library.final_control`` (default ``none``): with ``changed``, a program whose code is not the code it was adopted with,
or that could not be linked, is run as adopted from the same starts too. Those runs are a control of the library's
evolution, reported apart and never in the place of the final evaluation.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one import outcome as kept_programs
from friday_one import transfer

EVALUATED, NOT_RELINKED, UNRESOLVED, NOT_OFFERED = "evaluated", "not_relinked", "unresolved", "no_relinking"
LINKED = "linked"
FAILED = "relink_failed"  # an event of the campaign's log: a relink that did not work and is tried again
CONTROL = "library.final_control"


class _NotLinked(Exception):
    """A relink that failed, to be tried again after the other tasks."""


def starts_of(campaign: Any) -> list[tuple[str, int]]:
    return [("registered", int(campaign.seeds["first"])), ("ordinary", int(campaign.seeds["ordinary"])),
            *((f"fresh-{seed}", int(seed)) for seed in campaign.seeds["final_fresh"])]


def run(machine: Any) -> None:
    """Every task's row, in the campaign's order, then ``F:done``."""
    log, campaign = machine.log, machine.campaign
    if log.state().is_done("F:done"):
        return
    library = (log.state().outputs(f"T{len(campaign.tasks)}:settled") or {}).get("library")
    rows: dict[int, dict[str, Any]] = {}
    waiting = list(range(1, len(campaign.tasks) + 1))
    for last in (False, True):
        again = []
        for k in waiting:
            try:
                rows[k] = _task(machine, k, library, last=last)
            except _NotLinked:
                again.append(k)
        waiting = again
    machine._once(log, "F:done", lambda: {"library": library, "tasks": [rows[k] for k in sorted(rows)]})


def _task(machine: Any, k: int, library: str | None, *, last: bool) -> dict[str, Any]:
    from friday_one.machine import jsonable

    task = machine.campaign.tasks[k - 1]
    final = (machine.log.state().outputs(f"T{k}:settled") or {}).get("final_bundle")
    final = transfer.final_program(machine, k, final)  # the task's official version (`transfer.adoption`); the same program under the 1.0 rule
    # Track U: the program kept of an unresolved task runs here only when the campaign says so (``outcome.evaluation``);
    # its row says ``development: unresolved`` and ``program: kept``. None by default: such a task runs nothing, as in 1.0.
    # It is taken after track T's choice, which is for accepted programs only: a kept program is never an official version.
    kept = None if final else kept_programs.evaluated(machine.campaign, machine.log.state().outputs(f"T{k}:settled"))
    final = final or kept
    if not final or getattr(machine.ports.bundles, "relink", None) is None:
        return {"task": task, "verified": None, "outcome": UNRESOLVED if not final else NOT_OFFERED,
                "why": "unresolved" if not final else "no relinking against the final library is given"}
    told = _relink(machine, k, task, final, library, last=last)
    linked = told["bundle"]
    fit = told.get("compatibility") or {}
    row: dict[str, Any] = {"task": task, "verified": None, "outcome": told.get("outcome", LINKED), "compatibility": fit.get("verdict"),
                           "controlled_copy": (told.get("adopted") or {}).get("controlled_copy"), **kept_programs.label(kept)}
    if linked is None:
        row["why"] = told.get("why")
    else:
        row.update(outcome=EVALUATED, verified=_runs(machine, k, task, linked, "final"))
    other_code = linked is None or bool(fit.get("changed") or fit.get("collisions"))
    if machine.campaign.method(CONTROL) == "changed" and other_code:
        row["control"] = _runs(machine, k, task, jsonable(final), "control")
    if not kept:  # the five facts are of an accepted program; a kept one has its own record (``machine:kept``)
        _provenance(machine, k, told, row)
    return row


def _relink(machine: Any, k: int, task: str, final: Mapping[str, Any], library: str | None, *, last: bool) -> dict[str, Any]:
    from friday_one.machine import bundle_hash_of, jsonable

    bundles = machine.ports.bundles

    def effect() -> dict[str, Any]:
        why = None
        try:
            bundle = jsonable(bundles.relink(final, library))
        except Exception as error:  # noqa: BLE001 - whatever keeps one program from being linked is that program's row
            why = f"{type(error).__name__}: {str(error)[:2000]}"
            if not last:
                raise _NotLinked(why) from error
            bundle = None
        # The final release and the program the final evaluation runs: the relinked bundle and the one it was made from.
        told = {"bundle": bundle, "library": library, "final_release": machine.release(library), "bundle_hash": None if bundle is None else bundle_hash_of(bundle),
                "relinked_from": bundle_hash_of(final), "outcome": NOT_RELINKED if bundle is None else LINKED, **({} if why is None else {"why": why})}
        for name, reading in (("compatibility", lambda: bundles.fit(final, bundle, library, refused=why)), ("adopted", lambda: bundles.adopted(final))):
            if getattr(bundles, "fit" if name == "compatibility" else name, None) is not None:
                try:
                    told[name] = jsonable(reading())
                except Exception as error:  # noqa: BLE001 - a reading for the record keeps nothing from being evaluated
                    told[name] = {"not_read": f"{type(error).__name__}: {str(error)[:2000]}"}
        return told

    try:
        return machine._once(machine.log, f"F:T{k}:relink", effect)
    except _NotLinked as failed:
        machine.log.append(FAILED, task=task, library=library, error=str(failed))
        raise


def _runs(machine: Any, k: int, task: str, bundle: Mapping[str, Any], stage: str) -> list[dict[str, Any]]:
    return runs_of(machine, k, task, bundle, stage, starts_of(machine.campaign))


def runs_of(machine: Any, k: int, task: str, bundle: Mapping[str, Any], stage: str, starts: Sequence[tuple[str, int]], *, of_start: Callable[[int], Mapping[str, Any]] | None = None, **inputs: Any) -> list[dict[str, Any]]:
    """One valid run of ``bundle`` from each start (its label and seed); one more is made only after an invalid one.
    ``inputs``: what else each run's step says of itself, ``of_start``: and what it says of its seed (:mod:`friday_one.stage_given`)."""
    from friday_one.machine import PURPOSE, bundle_hash_of, jsonable

    host = machine.tc(k).episodes.bind("host", stage)
    told = []
    for label, seed in starts:
        prefix = f"run:host:{stage}-{label}:"
        start = machine.ports.make_start(task, seed, None)
        while not any(o.get("valid") for o in host.runs(prefix)) and len(host.runs(prefix)) < 2:
            machine._boundary()
            host.stage = f"{stage}-{label}"
            host._run(prefix, "run", start, lambda name: host._call(host.inner.formal, bundle, start, PURPOSE["frozen"], name=name),
                      {"recover": "formal", "bundle_hash": bundle_hash_of(bundle), "bundle": jsonable(bundle), "purpose": PURPOSE["frozen"], **inputs, **(of_start(seed) if of_start else {})})
        outcome = host.runs(prefix)[-1]  # the first valid run (one more is made only after an invalid one), else the last invalid
        told.append({"start": label, "valid": bool(outcome.get("valid")), "met": outcome.get("met") if outcome.get("valid") else None})
    return told


# ------------------------------------------------------------------------------------------------ the five facts
def _provenance(machine: Any, k: int, told: Mapping[str, Any], row: Mapping[str, Any]) -> None:
    """``provenance/final-T<k>.json``. A failure is kept beside the metrics' and stops nothing: every fact is in the logs."""
    from friday_one import provenance

    try:
        provenance.write(machine.campaign.provenance_dir / f"final-T{k}.json", facts(machine, k, told, row))
    except Exception as error:  # noqa: BLE001
        with open(machine.campaign.dir / "metrics.errors", "a", encoding="utf-8") as stream:
            stream.write(f"provenance/final-T{k}.json: {type(error).__name__}: {str(error)[:1000]}\n")


def _number(release: Any) -> int | None:
    return int(release[1:]) if isinstance(release, str) and release[:1] == "L" and release[1:].isdigit() else None


def facts(machine: Any, k: int, told: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    """What is known of one final program, five facts apart (see the module's text)."""
    from friday_one import provenance
    from friday_one.machine import bundle_hash_of

    log, state = machine.log.state(), machine.tc(k).log.state()
    settled = log.outputs(f"T{k}:settled") or {}
    first = state.outputs("machine:first_judged") or {}
    final, linked = settled["final_bundle"], told["bundle"]

    def program(bundle: Mapping[str, Any] | None) -> dict[str, Any] | None:
        if not bundle:
            return None
        session = Path(str(bundle.get("session_dir")))
        carried = provenance.dependencies(session, _offered(machine, session)) or {}
        return {"label": bundle.get("label"), "bundle_hash": bundle_hash_of(bundle), "session_dir": str(session), "package": carried.get("package"),
                "assembled_sha256": carried.get("assembled_sha256"), "library_functions": carried.get("functions") or []}

    released = []
    for j, task in enumerate(machine.campaign.tasks, 1):
        after = log.outputs(f"T{j}:settled") or {}
        released.append({"task": task, **(after.get("released_after") or machine.release(after.get("library")))})
    entries = sorted({str(item["entry"]) for item in _taken(told) if item.get("entry")})
    since, until = _number((settled.get("authored_with") or {}).get("release") or settled.get("previous")), _number(told.get("library"))
    later: Any = []
    if entries and since is not None and until is not None:
        from friday_one.curation import history

        later = history.changes(machine.campaign.store_dir, _with_dependencies(machine.campaign.store_dir, entries), after=since, until=until)
    ran = [{"start": sid.split(":")[2], "run": (o.get("run") or {}).get("name"), "valid": bool(o.get("valid")), "met": o.get("met") if o.get("valid") else None}
           for sid, o in state.done_with("run:host:final-")]
    return {
        "task": settled.get("task"),
        "authored": {**(program(first.get("bundle") or final) or {}), "library": settled.get("authored_with"), "accepted_at_verdict": first.get("accepted_at_verdict")},
        "adopted": {**(program(final) or {}), **(told.get("adopted") or {}), "same_as_authored": bundle_hash_of(final) == bundle_hash_of(first.get("bundle") or final)},
        "released_after": released,
        "later_changes": {"entries": entries, "after": settled.get("authored_with", {}).get("release") if isinstance(settled.get("authored_with"), Mapping) else settled.get("previous"),
                          "until": told.get("library"), "changes": later},
        "executed": {"outcome": row["outcome"], "why": row.get("why"), "library": told.get("final_release"), **(program(linked) or {}),
                     "relinked": linked is not None and linked.get("session_dir") != final.get("session_dir"), "runs": ran},
    }


def _taken(told: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """What the program takes from the library, as it was authored: ``{entry, version, code_sha256}`` of each name."""
    return [row["authored"] for row in (told.get("compatibility") or {}).get("taken") or () if row.get("authored")]


def _offered(machine: Any, session: Path) -> list[dict[str, Any]]:
    """The offers of the release a session's package is of (``<tag>-l<n>``)."""
    from friday_one import provenance

    label = ((provenance._read(session / "handover.json") or {}).get("package") or {}).get("label")
    number = str(label or "").rsplit("-l", 1)[-1]
    return list((provenance._read(Path(machine.campaign.store_dir) / "releases" / f"L{number}.json") or {}).get("offered") or ())


def _with_dependencies(store_dir: Path | str, entries: list[str]) -> list[str]:
    """The entries and every entry a version of them rests on, through every version they had."""
    from friday_one.curation import history

    known = history.Records(store_dir).entries
    found, waiting = set(), list(entries)
    while waiting:
        eid = waiting.pop()
        if eid not in found:
            found.add(eid)
            waiting += [other for item in (known.get(eid) or {}).get("versions") or () for other in item.get("depends_on") or ()]
    return sorted(found)
