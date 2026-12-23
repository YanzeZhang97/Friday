"""Events: what reopens a decision, computed by the Host from new rows, and how a session disposes of one.

Design: ``FRIDAY-1.0-DESIGN.md`` §8 item 6; ``C2-curator-algorithm.md`` §6 (conflict, friction, unblock, gap; recurrence
and dormancy are not in rc1); ``C1-curator-algorithm.md`` §4.4 (flags F2-F5). A decision is reopened by an event and by
nothing else. Events are append-only lines of ``events/<round>.jsonl``; a disposition is a later line (``disposed``)
that names the event.

**Blocking events (conflicts)** — a localised negative from a frozen program or a copy (C2 §3.4: "one localised − from
a frozen program or a copy opens a conflict and blocks promotion until the Curator disposes of it"):

``effect_contradicted``  (C2 §6, C1 F3) a skill's predicted effect contradicted in its own step.
``failed_with_conditions_holding``  (C2 §6) a skill's step failed, or an effect of it was contradicted, while every
    condition it was selected under held.
``lost_pair``  (C2 §6) a matched pair read ``lost`` (a gate, an adoption, a regression).
``tried_dropped``  (C1 F2, as C2 §6 restricts it) a version ran in a valid run of an earlier program of the task, the
    task's final frozen program executes no version of the entry, and one of those earlier runs did not meet. Without
    a failing run it is recorded, not blocking.
``challenged``  (C1 F5) a Proposer trial did not meet with the version executed, and the program frozen after it
    changed a call site or the registration of the entry, or the ports or parameters of its instance. Its ``retests`` say of each whether
    the change the trial's scene asks for came as asked (:func:`friday_one.retested.as_told`).

**Recorded, not blocking** (optional items): ``tried_dropped`` without a failing run; ``kept_unmet`` (C1 F4: the final
frozen program executes the version and none of its valid runs met; an episode-level reading, which C2 §12 does not
count against an entry); ``friction`` (code derived from the entry without a call, or a skill's functions entered
without the skill registered); ``gap`` (a condition, or a declared return, with ``n_gap`` evaluations and one value);
``unblock`` (a held hypothesis's needs all met; :mod:`.states`); ``new_version``, ``new_anchor`` (:mod:`.store`).

An open blocking event on a version blocks its promotion (rule V (c)) until it is disposed of with cited rows:
``attribute_elsewhere`` (the event's rows are marked and read ``0``), ``narrow`` (a scope sentence; the event's
negative rows become its boundary examples), ``repair`` (a new version; regression R is owed), ``withdraw``. A
non-blocking event may also be ``noted``.

**What is not enforced, as in 1.0** (Friday 1.0.1, register N-66; both are rules for the PI to set, and neither is built):

- *A round may close with a blocking event open.* The worklist lists it and ``close_round`` does not ask for it; the two
  tools say so, and the round's record names each one left (:func:`left_open`). A rule that asked for it would need a disposition without effect ("left open, because ..."): without
  one, ``attribute_elsewhere`` would be the cheapest way to close a round, and it takes the contradicting rows away.
- *``attribute_elsewhere`` is taken on a row that exists and a sentence.* Nothing checks that the cited row supports the
  attribution; the report counts these dispositions by round (:func:`attributed_elsewhere`).
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from friday_agent import library, skill_instance, skill_package

from . import store as st

BLOCKING = ("effect_contradicted", "failed_with_conditions_holding", "lost_pair", "tried_dropped", "challenged")
RECORDED = ("tried_dropped", "kept_unmet", "friction", "gap", "unblock", "new_version", "new_anchor")
DISPOSITIONS = ("attribute_elsewhere", "narrow", "repair", "withdraw", "noted")
N_GAP = 20
_ROW_ID = re.compile(r"E\d{4,}\.v\d+\.\d+")


# ----------------------------------------------------------------------------------- reading the log
def disposals(store: st.Store) -> dict[str, dict[str, Any]]:
    return {event["event"]: event for event in store.events() if event["kind"] == "disposed"}


def open_events(store: st.Store, *, entry: str | None = None, version: str | None = None, blocking: bool | None = None, task: str | None = None) -> list[dict[str, Any]]:
    """Events not yet disposed of, in the order written."""
    done = disposals(store)
    found = []
    for event in store.events():
        if event["kind"] == "disposed" or event["id"] in done:
            continue
        if entry is not None and event.get("entry") != entry:
            continue
        named = event.get("versions") or ([event["version"]] if event.get("version") else None)
        if version is not None and named is not None and version not in named:
            continue
        if blocking is not None and event["blocking"] != blocking:
            continue
        if task is not None and event.get("task") != task:
            continue
        found.append(event)
    return found


def open_conflicts(store: st.Store, entry: str, version: str | None = None) -> list[dict[str, Any]]:
    """The open blocking events on an entry (on one version of it when ``version`` is given)."""
    return [event for event in open_events(store, entry=entry, blocking=True) if version is None or version in (event.get("versions") or [event.get("version")])]


def _told(event: Mapping[str, Any]) -> dict[str, Any]:
    return {"event": event["id"], "kind": event["kind"], "entry": event.get("entry"), "version": event.get("version"), "since_round": event["round"]}


def left_open(store: st.Store) -> list[dict[str, Any]]:
    """The conflicts open now, in the order opened, each with its entry and the round it was opened in: what the Host's record
    of a round's closing names. No session is told it so; the worklist lists what is open in its own form."""
    return [_told(event) for event in open_events(store, blocking=True)]


def attributed_elsewhere(store: st.Store) -> dict[str, list[dict[str, Any]]]:
    """The conflicts disposed of by ``attribute_elsewhere``, by the round that did (in the order written): each took its event's
    rows out of every count, on a cited row nobody read against the attribution. An event that blocked nothing is not among them."""
    of = {event["id"]: event for event in store.events()}
    found: dict[str, list[dict[str, Any]]] = {}
    for done in disposals(store).values():
        if done["disposition"] == "attribute_elsewhere" and of[done["event"]]["blocking"]:
            found.setdefault(done["round"], []).append(_told(of[done["event"]]))
    return found


def _seen(store: st.Store, key: str) -> bool:
    return any(event.get("key") == key for event in store.events())


def _emit(store: st.Store, event: dict[str, Any]) -> dict[str, Any] | None:
    if _seen(store, event["key"]):
        return None
    return store.append_event(event)


# ----------------------------------------------------------------------------------- from new rows (at ingest)
def from_rows(store: st.Store, rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The conflicts that new rows open: rows of frozen programs and copies only (C2 §3.3 rule 4)."""
    grouped: dict[tuple[str, str, str, str], list[Mapping[str, Any]]] = {}
    for row in rows:
        if row["program_role"] not in st.COUNTED_ROLES or row["polarity"] != "-" or row.get("reading", "reading") != "reading":
            continue
        claim = row["claim"]
        if claim.startswith("effect("):
            kind = "effect_contradicted"
        elif claim.startswith("condition("):
            kind = "failed_with_conditions_holding"
        elif claim.startswith("replaces("):
            kind = "lost_pair"
        else:
            continue
        grouped.setdefault((kind, row["entry"], row["version"], row["run"]), []).append(row)
    emitted = []
    for (kind, entry, version, run), of_kind in grouped.items():
        first = of_kind[0]
        event = _emit(store, {
            "kind": kind, "key": f"{kind}|{entry}|{version}|{run}", "entry": entry, "version": version, "task": first["task"], "run": run,
            "rows": [row["id"] for row in of_kind], "claims": sorted({row["claim"] for row in of_kind}), "program_role": first["program_role"],
            "experiment": first.get("experiment"), "blocking": True,
        })
        if event is not None:
            emitted.append(event)
    return emitted


# ----------------------------------------------------------------------------------- at the end of a task
def call_sites(program_text: str | None, name: str) -> list[tuple[str, int]]:
    """Where a program calls ``name``: the top-level function of each call and how many calls it holds there."""
    if not program_text:
        return []
    found: dict[str, int] = {}
    for node in ast.parse(program_text).body:
        owner = node.name if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) else "<module>"
        count = sum(1 for item in ast.walk(node) if isinstance(item, ast.Call) and isinstance(item.func, ast.Name) and item.func.id == name)
        if count:
            found[owner] = found.get(owner, 0) + count
    return sorted(found.items())


def _wiring(declaration: str | None, name: str) -> dict[str, Any] | None:
    """What a declaration says of its instance of the library's skill ``name``: the ``ports`` and ``parameters`` of its reference;
    None when it does not take the skill, or takes it as it is."""
    try:
        listed = json.loads(declaration or "{}").get("skills") or ()
    except (ValueError, AttributeError):
        return None
    taken = next((item for item in listed if isinstance(item, Mapping) and item.get(skill_package.SHARED) == name), {})
    return {key: taken[key] for key in (skill_instance.PORTS, skill_instance.PARAMETERS) if taken.get(key)} or None


def _registered(declaration: str | None, package_dir: Any) -> list[str]:
    if declaration is None:
        return []
    try:
        return list(skill_package.expand_declaration(declaration, package_dir)[1]["shared"])
    except ValueError:
        return []


def detect_task(store: st.Store, task: str, runs: Sequence[Any], *, final_program: str | None, events: Sequence[Mapping[str, Any]] | None = None) -> list[dict[str, Any]]:
    """The task-level events of one task (C1 F2, F4, F5; C2 friction), from its rows and runs. ``runs``: the task's
    :class:`friday_one.curation.ledger.RunInput` objects; ``final_program``: its final frozen program; ``events``: the
    task's event log, of which F5 reads the machine's ``challenge_revision`` and ``retest_read`` events and the
    Proposer's ``proposer_trial_read`` events (None: F5 knows a trial by its purpose and compares with the final program)."""
    emitted: list[dict[str, Any]] = []
    valid = {run.name: run for run in runs if run.valid}
    final_runs = [run for run in valid.values() if run.program == final_program and run.program_role == "own_frozen"]
    final_names = {run.name for run in final_runs}
    task_rows = [row for row in store.rows(task=task)]
    executes = [row for row in task_rows if row["claim"] == "executes" and row["polarity"] == "+" and row["run"] in valid]
    ingested = store.ingested()

    def met(run_name: str) -> bool | None:
        return (ingested.get(run_name) or {}).get("met")

    if final_runs:
        in_final = {row["entry"] for row in executes if row["run"] in final_names}
        # ---- F2: tried in an earlier program of this task, dropped by its final frozen program
        earlier: dict[str, list[Mapping[str, Any]]] = {}
        for row in executes:
            if row["run"] in final_names or row["entry"] in in_final:
                continue
            if task in store.entry(row["entry"]).get("source_tasks", ()):
                continue
            earlier.setdefault(row["entry"], []).append(row)
        for entry, of_entry in earlier.items():
            failing = sorted({row["run"] for row in of_entry if met(row["run"]) is False})
            versions = sorted({row["version"] for row in of_entry})
            event = _emit(store, {
                "kind": "tried_dropped", "key": f"tried_dropped|{entry}|{task}|{final_program}", "entry": entry, "version": versions[-1] if len(versions) == 1 else None,
                "versions": versions, "task": task, "rows": [row["id"] for row in of_entry], "runs": sorted({row["run"] for row in of_entry}),
                "after_failure": bool(failing), "failing_runs": failing, "final_program": final_program, "blocking": bool(failing),
            })
            if event is not None:
                emitted.append(event)
        # ---- F4: the final frozen program executes the version and none of its valid runs met
        if not any(met(name) is True for name in final_names):
            by_version: dict[tuple[str, str], list[Mapping[str, Any]]] = {}
            for row in executes:
                if row["run"] in final_names:
                    by_version.setdefault((row["entry"], row["version"]), []).append(row)
            for (entry, version), of_version in by_version.items():
                event = _emit(store, {"kind": "kept_unmet", "key": f"kept_unmet|{entry}|{version}|{task}|{final_program}", "entry": entry, "version": version, "task": task,
                                      "rows": [row["id"] for row in of_version], "final_program": final_program, "blocking": False})
                if event is not None:
                    emitted.append(event)
        # ---- friction: code derived from the entry without a call; a skill's functions entered without the skill registered
        for row in task_rows:
            if row["claim"] != "derived" or row["entry"] in in_final:
                continue
            event = _emit(store, {"kind": "friction", "key": f"friction|derived|{row['entry']}|{task}|{final_program}", "entry": row["entry"], "version": row["version"], "task": task,
                                  "rows": [row["id"]], "what": "derived_without_call", "function_of_the_part": row["locus"].get("function_of_the_part"), "blocking": False})
            if event is not None:
                emitted.append(event)
        for run in final_runs:
            if run.package_dir is None:
                continue
            registered = set(_registered(run.declaration, run.package_dir))
            entered = {store.entry(row["entry"])["name"] for row in executes if row["run"] == run.name}
            for name, catalog in skill_package.shared_entries(run.package_dir).items():
                if name in registered:
                    continue
                touched = sorted(set(library._entry_functions(catalog)) & entered)
                skill_entry = store.entry_by_name(name)
                if touched and skill_entry is not None:
                    event = _emit(store, {"kind": "friction", "key": f"friction|unregistered|{skill_entry['id']}|{task}|{final_program}", "entry": skill_entry["id"],
                                          "version": None, "task": task, "what": "functions_entered_without_registration", "functions": touched, "run": run.name, "blocking": False})
                    if event is not None:
                        emitted.append(event)
    # ---- F5 (challenged): a Proposer trial failed with the version executed, and the Actor's revision that cites the
    # trial changed a call site of the item, whether its program registers it or how it wires it. With the task's events, the revision is
    # the machine's ``challenge_revision`` event that cites the trial, and the revised program is its ``program`` (read
    # from a run of it: the retest's, or another); without them, a run whose purpose names a trial, and the final program.
    emitted += _challenged(store, task, valid, executes, final_runs, final_program, met, events)
    emitted += detect_gaps(store)
    return emitted


TRIAL_READ, REVISION, RETEST = "proposer_trial_read", "challenge_revision", "retest_read"  # friday_one.questions


def _kind(event: Mapping[str, Any]) -> Any:
    return event.get("kind", event.get("event"))


def _trial_failed(read: Mapping[str, Any] | None) -> bool | None:
    """What the Proposer's reading of a trial says of its outcome: failed (not completed, or a principle violated), met, or None."""
    if not read or read.get("valid") is False:
        return None
    answers = read.get("answers") if isinstance(read.get("answers"), Mapping) else {}
    if read.get("completed") is False or any(value == "violated" for value in answers.values()):
        return True
    if read.get("completed") is True and answers and all(value == "met" for value in answers.values()):
        return False
    return None


def _challenged(store: st.Store, task: str, valid: Mapping[str, Any], executes: Sequence[Mapping[str, Any]], final_runs: Sequence[Any], final_program: str | None,
                met: Any, events: Sequence[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    from friday_one import questions, retested

    emitted: list[dict[str, Any]] = []
    of_task = [event for event in events or () if event.get("task") in (None, task)]
    asking = {str(read.get("run")) for item in questions.fold(of_task, task).questions for trial in item.get("trials") or () if trial.get("during")
              for read in [item["readings"].get(trial["neutral"]) or {}]}  # the trials whose scene asks the Host for a change
    told_of: dict[str, list[dict[str, Any]]] = {}
    reads = {str(event.get("run")): event for event in of_task if _kind(event) == TRIAL_READ and event.get("run") is not None}
    retests: dict[str, list[Mapping[str, Any]]] = {}
    for event in of_task:
        if _kind(event) == RETEST and event.get("of") is not None:
            retests.setdefault(str(event["of"]), []).append(event)
    if events is not None:
        pairs = [(str(run), event) for event in of_task if _kind(event) == REVISION and (event.get("code_changed") or event.get("library_changed")) for run in event.get("cites") or ()]
    else:
        pairs = [(run.name, None) for run in valid.values() if "trial" in (run.purpose or "")]
    final_text = next((run.program_text for run in final_runs if run.program_text is not None), None)
    final_declaration = next((run.declaration for run in final_runs if run.declaration is not None), None)
    for name_of_trial, revision in pairs:
        trial = valid.get(name_of_trial)
        if trial is None:
            continue
        failed = met(trial.name) is False if met(trial.name) is not None else _trial_failed(reads.get(trial.name))
        if not failed:
            continue
        if revision is None:
            revised_program, text, declaration = final_program, final_text, final_declaration
        else:
            revised_program = revision.get("program")
            of_the_trial = [valid.get(str(item.get("run"))) for item in retests.get(trial.name, ())]
            source = next((run for run in [*of_the_trial, *valid.values()] if run is not None and run.program == revised_program and run.program_text is not None), None)
            text, declaration = (source.program_text, source.declaration) if source is not None else (None, None)
        if text is None or trial.program == revised_program:
            continue
        if trial.name not in told_of:
            told_of[trial.name] = [retested.as_told(trial.name in asking, item, look=retested.reader(), host=getattr(valid.get(str(item.get("run"))), "host_dir", None))
                                   for item in retests.get(trial.name, ())]
        for row in executes:
            if row["run"] != trial.name:
                continue
            name = store.entry(row["entry"])["name"]
            before = (call_sites(trial.program_text, name), name in _registered(trial.declaration, trial.package_dir), _wiring(trial.declaration, name))
            after = (call_sites(text, name), name in _registered(declaration, trial.package_dir), _wiring(declaration, name))
            if before == after:
                continue
            event = _emit(store, {"kind": "challenged", "key": f"challenged|{row['entry']}|{row['version']}|{trial.name}", "entry": row["entry"], "version": row["version"],
                                  "task": task, "run": trial.name, "rows": [row["id"]], "revised_program": revised_program,
                                  "call_sites": {"before": before[0], "after": after[0]}, "registered": {"before": before[1], "after": after[1]},
                                  **({"instance": {"before": before[2], "after": after[2]}} if before[2] != after[2] else {}),
                                  "retests": told_of[trial.name], "blocking": True})
            if event is not None:
                emitted.append(event)
    return emitted


def detect_gaps(store: st.Store, *, n_gap: int = N_GAP) -> list[dict[str, Any]]:
    """A condition of an offered entry, or a declared return, evaluated ``n_gap`` times with one single value (C2 §6 gap)."""
    emitted = []
    for entry in store.entries():
        for version in entry["versions"]:
            if version["status"] != "published":
                continue
            values: dict[str, dict[str, int]] = {}
            for row in store.rows(entry["id"], version["version"]):
                if row.get("reading") == "evaluations" and row["claim"].startswith("condition("):
                    told = values.setdefault(row["claim"], {})
                    for key in ("holds", "fails"):
                        told[key] = told.get(key, 0) + int((row.get("detail") or {}).get(key, 0))
                elif row["claim"] == "returns":
                    told = values.setdefault("returns", {})
                    value_class = row["locus"].get("value_class")
                    told[value_class] = told.get(value_class, 0) + int(row.get("count") or 1)
            for claim, told in values.items():
                seen = {key: count for key, count in told.items() if count}
                if sum(seen.values()) >= n_gap and len(seen) == 1:
                    event = _emit(store, {"kind": "gap", "key": f"gap|{entry['id']}|{version['version']}|{claim}", "entry": entry["id"], "version": version["version"], "claim": claim,
                                          "evaluations": sum(seen.values()), "value": next(iter(seen)), "blocking": False})
                    if event is not None:
                        emitted.append(event)
    return emitted


# ----------------------------------------------------------------------------------- disposing of an event
def dispose(store: st.Store, event_id: str, disposition: str, records: Sequence[str], *, text: str | None = None, version: str | None = None, by: str = "curator") -> dict[str, Any]:
    """A session's disposition of an event, validated in the call (every finding at once). ``records``: row ids, runs
    or experiments it rests on; a blocking event cites at least one row. ``text``: the scope sentence (``narrow``) or the
    reason (``withdraw``, ``attribute_elsewhere``). ``version``: the repaired version (``repair``)."""
    findings: list[str] = []
    events = {event["id"]: event for event in store.events()}
    event = events.get(event_id)
    if event is None or event["kind"] == "disposed":
        raise st.StoreError([f"no event `{event_id}` to dispose of"])
    if event_id in disposals(store):
        findings.append(f"`{event_id}` is disposed of already")
    if disposition not in DISPOSITIONS:
        findings.append(f"a disposition is one of {', '.join(DISPOSITIONS)}")
    if disposition == "noted" and event["blocking"]:
        findings.append("a conflict is disposed of by attribute_elsewhere, narrow, repair or withdraw, with the rows that support it")
    ingested = store.ingested()
    experiments = {item["id"] for item in store.experiments()}
    cited_rows = []
    for record in records:
        if _ROW_ID.fullmatch(str(record)):
            if store.row_or_none(record) is None:
                findings.append(f"no row `{record}`")
            else:
                cited_rows.append(record)
        elif record not in ingested and record not in experiments:
            findings.append(f"`{record}` is no row, run or experiment of the store")
    if event["blocking"] and not cited_rows:
        findings.append("a conflict is disposed of with the rows that support the disposition")
    entry = event.get("entry")
    if disposition in ("narrow", "attribute_elsewhere", "withdraw") and not (isinstance(text, str) and text.strip()):
        findings.append(f"`{disposition}` says {'the narrower scope' if disposition == 'narrow' else 'why'} in a sentence")
    if disposition == "repair":
        try:
            repaired = store.version(entry, version) if entry and version else None
        except KeyError:
            repaired = None
        if repaired is None or repaired["version"] == event.get("version"):
            findings.append("`repair` names the new version of the entry (added with add_version)")
    if disposition in ("narrow", "attribute_elsewhere", "repair", "withdraw") and not entry:
        findings.append("this event concerns no entry")
    if findings:
        raise st.StoreError(findings)
    negative = [row_id for row_id in event.get("rows") or () if (store.row_or_none(row_id) or {}).get("polarity") == "-"]
    told: dict[str, Any] = {}
    if disposition == "attribute_elsewhere" and event.get("rows"):
        store.mark_rows(list(event["rows"]), "attributed_elsewhere", records=list(records), why=str(text), event=event_id, by=by)
    elif disposition == "narrow":
        citations = [{"row": row_id, "polarity": "-"} for row_id in negative] + [row_id for row_id in cited_rows if row_id not in negative and store.row(row_id)["entry"] == entry
                                                                                and store.effective_polarity(store.row(row_id)) == "+"]
        told["scope"] = store.add_scope(entry, str(text), citations, by=by, narrows=event_id)["id"]
        if negative:
            store.mark_rows(negative, "boundary_of_scope", records=list(records), why=str(text), event=event_id, by=by)
    elif disposition == "repair":
        told["regression_owed"] = {"entry": entry, "from_version": event.get("version"), "to_version": store.version(entry, version)["version"]}
    elif disposition == "withdraw":
        store.withdraw_entry(entry, why=str(text), records=list(records), by=by)
    return store.append_event({"kind": "disposed", "key": f"disposed|{event_id}", "event": event_id, "of_kind": event["kind"], "entry": entry, "version": event.get("version"),
                               "disposition": disposition, "records": list(records), "text": text, "disposed_by": by, "blocking": False, **told})
