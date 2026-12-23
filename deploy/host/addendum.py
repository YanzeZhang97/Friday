"""An addendum of a campaign's registrations that names a change of the host's logic. Host side, CPU.

    deploy/friday campaign addendum show "WHAT CHANGED AND AT WHOSE WORD" [--term NAME] [--limits FILE]
    deploy/friday campaign addendum write "WHAT CHANGED AND AT WHOSE WORD" [--term NAME] [--limits FILE]

A registration holds the digest of the host's own logic (friday_agent.cycle_host.host_record: every source file of the framework,
the files of deploy/ that drive a campaign, the launchers, the simulator's adapter), and a step that changes anything is refused
once that digest is another one. An addendum beside the registration names the digest as it is now, with what changed and at
whose word; it replaces no term, and adds none unless one is named. One is written for the sequence's registration and for the
registration of every task whose cycle is not closed, each once for a given state of the host's logic. (The operator's
addendum40a.py of round 40 at UIC, in general form.) Moving the checkout or the campaign's directory changes the digest as well:
the paths are part of it.

`--term NAME` (framework 0.56.0) adds a term to the registrations that do not hold it: one of TERMS, a switch the framework lets an
open sequence and an open cycle be given (friday_agent.sequence.SEQUENCE_ADDENDUM_TERMS, friday_agent.cycle_core.ADDENDUM_TERMS). It
is written as `true`. A registration that holds the term already, in itself or in an earlier addendum, is given no second one.
`--term` may be given more than once: `selective_review` (framework 0.57.0) goes with `evidence_across_tasks`, and a campaign that
holds neither is given both by one addendum. Framework 0.58.0 adds three: `function_scopes` (a claim of scope may be about a
function of the library; until then no campaign could be given it), `shared_already` (goes with `whole_skills`, which no addendum
adds) and `look_evidence` (goes with `selective_review` and `function_scopes`). A term that goes with another is refused here when
the registration holds the other neither in itself, in an earlier addendum, nor among the terms of the same call. `function_scopes`
and `shared_already` are read when a hand-over is taken: the hand-over of a session that is open when they are added is checked
with them, though its task did not tell of them. `look_evidence` is read when a session is prepared: a session that is open
then is taken as it was prepared, and the term holds from the next one on.

`--limits FILE` (framework 0.58.0) raises what a session may use and how many sessions a task may open, for the tasks that are
registered after it and for the choices of a next task after it (friday_agent.sequence.RAISE_TERM). FILE is JSON that names the
numbers to raise, each by its name in the registration's terms:

    {"allowances_tokens": {"curator": 4000000}, "estimates_tokens": {...}, "wall_clock_s": {"curator": 10800},
     "limits": {"sessions": {"curator": 16}, "returns_to_the_curator": 6}}

It is written to the addendum of the sequence's registration alone: the registration of a task that is registered keeps its own
numbers, so a raise is written at a boundary, before the task it is meant for is registered. A number is raised and never
lowered: one below what holds now is refused, and so is a call that raises nothing. How much evidence a decision takes (the trials,
the candidates and the repairs of a round) is no number an addendum names. `show` prints what would hold after it.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import places as P

import friday_agent
from friday_agent import cycle_core, cycle_host, sequence

# The terms `--term` may add: switches (written as `true`) that the framework lets an open sequence and an open cycle be given.
TERMS = tuple(name for name in ("evidence_across_tasks", "selective_review", "function_scopes", "shared_already", "look_evidence")
              if name in getattr(sequence, "SEQUENCE_ADDENDUM_TERMS", ()) and name in getattr(cycle_core, "ADDENDUM_TERMS", ()))
# What a term goes with (framework 0.58.0): the registration holds these, or the same call adds them.
GOES_WITH = {"selective_review": ("evidence_across_tasks",), "shared_already": ("whole_skills",), "look_evidence": ("selective_review", "function_scopes")}


def open_registrations() -> list[Path]:
    found = [P.registration()]
    registered = json.loads(P.registration().read_text(encoding="utf-8"))
    state = P.HOST / registered["dir"] / "sequence.json"
    if state.is_file():
        for task in json.loads(state.read_text(encoding="utf-8"))["tasks"]:
            cycle = P.HOST / task["cycle_dir"] / "state.json"
            if not (cycle.is_file() and json.loads(cycle.read_text(encoding="utf-8")).get("closed")):
                found.append(P.HOST / task["registration"])
    return found


def limits_now() -> dict:
    """The terms of the sequence's registration as they hold now: as registered, with what earlier addenda raised."""
    path = P.registration()
    earlier = [told for item in sorted(path.parent.glob(path.stem + ".addendum-*.json")) if (told := (json.loads(item.read_text(encoding="utf-8")).get("terms") or {}).get(sequence.RAISE_TERM))]
    return sequence.raised(json.loads(path.read_text(encoding="utf-8"))["terms"], earlier)


def addendum(path: Path, what: str, terms: tuple[str, ...] = (), raised: dict | None = None) -> tuple[Path | None, dict]:
    registered = json.loads(path.read_text(encoding="utf-8"))
    before = registered.get("host") or registered.get("host_at_registration") or {}
    record = cycle_host.host_record(scripts=registered.get("host_scripts") or (), world=P.WORLD)
    existing = sorted(path.parent.glob(path.stem + ".addendum-*.json"))
    allowed = [before.get("sha256"), *[json.loads(item.read_text(encoding="utf-8")).get("host_sha256") for item in existing]]
    held = {*registered, *[key for item in existing for key in (json.loads(item.read_text(encoding="utf-8")).get("terms") or {})]}
    added = {name: True for name in terms if name not in held}
    if raised is not None and path == P.registration():
        added[sequence.RAISE_TERM] = raised      # framework 0.58.0: of the sequence alone, and beside what an earlier addendum raised
    told = {"entry": "addendum", "to": path.name, "to_sha256": P.sha256(path), "by": P.experiment()["by"], "at": time.strftime("%F %T %Z"), "what": what, "terms": added,
            "framework_version": friday_agent.FRAMEWORK_VERSION, "host_sha256": record["sha256"], "host": {key: record[key] for key in ("framework_version", "framework_sources_sha256", "driver", "scripts")},
            "host_before": before.get("sha256"), "framework_sources_unchanged": record["framework_sources_sha256"] == before.get("framework_sources_sha256"), "checkout": P.checkout()}
    if record["sha256"] in allowed and not added:
        return None, told
    return path.parent / f"{path.stem}.addendum-{len(existing) + 1}.json", told


def main() -> int:
    arguments, terms = list(sys.argv[1:]), []
    while "--term" in arguments:
        at = arguments.index("--term")
        if at + 1 >= len(arguments) or arguments[at + 1] not in TERMS:
            raise SystemExit(f"addendum --term NAME: one of {', '.join(TERMS) or '(none under this framework tree)'}")
        terms.append(arguments[at + 1])
        del arguments[at:at + 2]
    raised = None
    if "--limits" in arguments:
        at = arguments.index("--limits")
        if not hasattr(sequence, "RAISE_TERM"):
            raise SystemExit("addendum --limits FILE: this framework tree lets no addendum raise a limit (framework 0.58.0 does)")
        if at + 1 >= len(arguments) or not Path(arguments[at + 1]).is_file():
            raise SystemExit("addendum --limits FILE: a JSON file that names the numbers to raise")
        try:
            raised = json.loads(Path(arguments[at + 1]).read_text(encoding="utf-8"))
        except ValueError as error:
            raise SystemExit(f"addendum --limits {arguments[at + 1]}: not JSON ({error})") from None
        del arguments[at:at + 2]
        now = limits_now()
        found = sequence.raise_refusals(now, raised)
        if found:
            raise SystemExit("addendum --limits: " + "; ".join(found) + ": nothing was written")
        if sequence.raised(now, [raised]) == now:
            raise SystemExit("addendum --limits: every number named is what holds now: it raises nothing, and nothing was written")
    if len(arguments) != 2 or arguments[0] not in ("show", "write") or not arguments[1].strip():
        raise SystemExit('addendum show|write "WHAT CHANGED AND AT WHOSE WORD" [--term NAME] [--limits FILE]')
    sys.argv = [sys.argv[0], *arguments]
    # Framework 0.58.0: a term that goes with another is given to a registration that holds the other, or is given both by the same call.
    for path in open_registrations():
        registered = json.loads(path.read_text(encoding="utf-8"))
        held = {key for key, value in registered.items() if value is True} | {key for item in sorted(path.parent.glob(path.stem + ".addendum-*.json")) for key in (json.loads(item.read_text(encoding="utf-8")).get("terms") or {})}
        for term in terms:
            missing = [other for other in GOES_WITH.get(term, ()) if other not in held and other not in terms]
            if missing:
                raise SystemExit(f"addendum --term {term}: it goes with {', '.join(f'`{other}`' for other in missing)}, which {path.name} does not hold: nothing was written")
    for path in open_registrations():
        target, told = addendum(path, sys.argv[2], tuple(terms), raised)
        written = False
        if target is not None and sys.argv[1] == "write":
            target.write_text(json.dumps(told, indent=1), encoding="utf-8")
            target.chmod(0o400)
            written = True
        print(json.dumps({"to": path.name, "needed": target is not None, "addendum": None if target is None else target.name, "terms": told["terms"], "host_sha256": told["host_sha256"][:16], "host_before": (told["host_before"] or "")[:16],
                          "framework": told["framework_version"], "framework_sources_unchanged": told["framework_sources_unchanged"], "written": written}))
    if raised is not None:
        after = sequence.raised(limits_now(), [] if sys.argv[1] == "write" else [raised])
        print(json.dumps({"limits_for_the_tasks_registered_after": {"allowances_tokens": after["allowances_tokens"], "estimates_tokens": after["estimates_tokens"], "wall_clock_s": after["wall_clock_s"],
                                                                   "limits": {"sessions": after["limits"]["sessions"], "returns_to_the_curator": after["limits"]["returns_to_the_curator"]}}, "written": sys.argv[1] == "write"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
