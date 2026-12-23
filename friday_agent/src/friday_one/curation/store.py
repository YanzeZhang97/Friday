"""The Curator's store: one authoritative copy of units, hypotheses, entries, evidence rows, experiments, events, rounds and releases.

Design: ``FRIDAY-1.0-DESIGN.md`` §8 and ``C2-curator-algorithm.md`` §9.1 of the development record. Every write is one
validated operation; it is appended, with who made it, to the log of the round it was made in
(``rounds/<round>.jsonl``). A write that does not validate changes nothing and raises :class:`StoreError` with every
finding at once. The evidence rows and the events are append-only; a disposition never deletes a row, it adds a mark.

Layout (``<dir>/``)::

    meta.json                          the order of the tasks and the counters that name new objects
    units/<task>.json                  Host. The units of a task's frozen program (:mod:`.units`)
    claims/<task>.json                 Host. The conditions and effects of its skills, only under ``curator.planning_view: claims`` (:mod:`.planning_view`)
    hypotheses/<id>.json               Curator, through tools
    entries/<id>.json                  one per library function or catalog skill, with its versions
    ledger/<entry>/<version>.jsonl     evidence rows, append-only (:mod:`.ledger`)
    ledger/counters.json               per (entry, version, claim, task, grade, role class): n+, n-, n0, starts
    ledger/marks.jsonl                 marks on rows (``attributed_elsewhere``, ``boundary_of_scope``), append-only
    ledger/ingested.json               the runs whose rows are in the ledger
    ledger/controls.json               valid control runs (an original, a program with an entry disabled) by bundle and start
    experiments/<id>.json              registered before any episode of it runs
    events/<round>.jsonl               Host (:mod:`.conflicts`); a disposition is a later line of the same log
    rounds/<round>.jsonl               every operation that changed the store, in order
    releases/L<n>.json                 the (entry, version, state) set offered to the next Actor
    starts/<task>.json                 the starts the Host found eligible for a task (its frozen original met from them)
    earlier/<kind>/<id>.jsonl          the form of a hypothesis, an experiment, a disposition or a list of starts that a later round replaced:
                                       with the entries' own histories, every state of the store is recoverable (:mod:`.history`)
    <any file of lines>.torn           what a write that was cut (a kill, a full disk) left at the end of that file, set aside before the
                                       next append and never deleted; a read passes over it, and over nothing else

A session never writes a state: the state of an entry (``entry["state"]``) is written only by
:func:`friday_one.curation.states.derive_all`, through :meth:`Store.set_state`, which refuses any writer but the Host.

Identifiers: entries ``E0001``, hypotheses ``H0001``, experiments ``X0001``, events ``V00001``, scope sentences
``S1`` (within their entry), evidence rows ``E0001.v2.17`` (entry, the ordinal of the version in the entry, the line
of the row in that version's file). Tasks keep their names (``libero_10/7``); a file is named with ``/`` written ``--``.
"""

from __future__ import annotations

import datetime as _dt
import fcntl
import io
import json
import os
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

# ----------------------------------------------------------------------------------- vocabularies
ENTRY_KINDS = ("utility", "operation", "check", "condition", "effect_prediction", "skill")
UNIT_KINDS = ("function", "skill")
CLAIM_KINDS = ("condition", "effect")  # units under `claims/`, there only under ``curator.planning_view: claims`` (:mod:`friday_one.curation.planning_view`)
PROGRAM_ROLES = ("own_frozen", "own_development", "copy_mechanical", "copy_curator", "copy_actor")
COPY_ROLES = ("copy_mechanical", "copy_curator", "copy_actor")
COUNTED_ROLES = ("own_frozen", *COPY_ROLES)  # rows of these count toward rule V and open conflicts (C2 §3.3 rule 4)
ROLE_CLASSES = ("frozen", "copy", "development")
POLARITIES = ("+", "-", "0")
GRADES = ("controlled", "natural")
INDEPENDENCE = ("source", "other_task_curator", "other_task_actor")
READINGS = ("reading", "refusal", "evaluations", "derived", "count", "interrupted_by_the_host")  # the last: friday_one.forms.INTERRUPTED, a row of the step the Host's own change came in
MARKS = ("attributed_elsewhere", "boundary_of_scope")
DISPOSITIONS = ("keep_local", "covered_by", "hypothesis", "lifted")
GROUNDS = ("shown", "judged")
HYPOTHESIS_KINDS = ("component", "skill")
ON_CLAIMS = "claim"  # the kind of a hypothesis one of whose anchors is a claim: the Host's reading of its anchors, which nobody states
HYPOTHESIS_STATUS = ("open", "withdrawn", "realised")  # held / ready are the Host's reading of `needs` (states.py)
DIFFERENCE_CLASSES = ("observation", "binding", "parameter", "goal_dependency", "branch", "separate")
NEEDS = ("entry_state", "eligible_starts", "anchors_in_tasks", "executed", "other")
EXPERIMENT_KINDS = ("gate", "try", "adoption", "sweep", "regression", "probe", "reliance")
EXPERIMENT_BY = ("session", "host")
RUN_SETS = ("working", "confirmation", "disabled", "original", "sweep", "regression", "reliance", "try")
# What an experiment cost (``costs``). Every key is ADDED: a write hands what that write spent, and the store adds it to
# what the record holds (``episodes_by_phase``: each phase's figure to that phase's). No key is replaced by a later write
# and any other key is refused. ``episodes`` is the count of the record's episode runs (:func:`episode_runs`) and of
# ``episodes_unscored``: the episodes charged whose run the machine has not scored, so that no run of theirs is named.
COSTS_ADDED = ("episodes", "episodes_unscored", "tokens", "seconds")
COSTS_ADDED_BY_PHASE = "episodes_by_phase"
GATE_OUTCOMES = ("passed", "failed:G1", "failed:G2", "failed:G3", "failed:G4", "failed:G5", "not_started:budget")
OUTCOMES = {
    "gate": GATE_OUTCOMES, "adoption": GATE_OUTCOMES, "regression": ("passed", "failed"), "reliance": ("met", "not_met"),
    "try": ("done",), "sweep": ("done",), "probe": ("done",),
}
VERSION_STATUS = ("draft", "published", "rejected", "superseded", "observed")
SCOPE_TYPES = ("shown", "shown_earlier", "stated")  # `shown_earlier`: by an earlier version of the code (read for a version, never written)
WRITERS = ("host", "curator")
CLAIM = re.compile(r"(executes|met_with|selected|returns|enclosing_step|derived|replaces\([^()]{1,120}\)|effect\([^()]{1,120}\)|condition\([^()]{1,120}\))")
_ROW_ID = re.compile(r"(E\d{4,})\.v(\d+)\.(\d+)")
_SHA = re.compile(r"[0-9a-f]{64}")
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,79}")
ROUND_HOST = "_host"  # the log of what the Host writes outside any round


class StoreError(ValueError):
    """A write that does not validate. ``findings``: every reason, at once; nothing was changed."""

    def __init__(self, findings: Sequence[str]) -> None:
        self.findings = list(findings)
        super().__init__("; ".join(self.findings))


def slug(task: str) -> str:
    """The file name of a task: its name with ``/`` written ``--``."""
    if not isinstance(task, str) or not task or "--" in task or task.startswith(".") or any(ch in task for ch in "\\\0\n"):
        raise StoreError([f"`{task}` is not a task name the store can keep"])
    return task.replace("/", "--")


def role_class(program_role: str) -> str:
    """``frozen``, ``copy`` or ``development``: how a row's program counts (C2 §3.3 rule 4)."""
    return "frozen" if program_role == "own_frozen" else "copy" if program_role in COPY_ROLES else "development"


def returns_findings(returns: Any) -> list[str]:
    """What keeps the values of a function from being kept as ``returns``: the one check of an entry's documentation and of
    an edit or a repair of its code (Friday 1.0.1; 1.0 checked the documentation alone, and an edit's ``not_ok`` that was a
    text gave a disabled function that returned its first letter). None is no values given."""
    if returns is None or (isinstance(returns, Mapping) and isinstance(returns.get("ok"), list) and isinstance(returns.get("not_ok"), list)):
        return []
    return ["`returns` is {ok: [values], not_ok: [values]}"]


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    with open(temporary, "w", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def _read_json(path: Path, default: Any = None) -> Any:
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


TORN = ".torn"  # beside a file of lines: what cut writes left at its end, a line each with when it was set aside


def _fragment(data: bytes) -> bytes:
    """What a cut write left at the end of a file of lines: a last line that has no end and does not parse; b"" when there is
    none. No part of a record parses, so a last line that lacks its end alone is a record. A line that does not parse and
    has its end, or stands before another, was not cut: that is damage, and whoever reads it raises."""
    last = data[data.rfind(b"\n") + 1:]
    try:
        if last.strip():
            json.loads(last.decode("utf-8"))
    except ValueError:  # a character that was cut is one too
        return last
    return b""


def _mend_end(path: Path, descriptor: int) -> None:
    """Before an append, under its lock: a record is never joined to what a cut write left. The fragment is kept beside the
    file (:data:`TORN`) and the file cut back to its last whole line; a record that lacks its end alone is given it."""
    with open(path, "rb") as held:
        if not held.seek(0, os.SEEK_END):
            return
        held.seek(-1, os.SEEK_END)
        if held.read(1) == b"\n":
            return
        held.seek(0)
        data = held.read()
    if fragment := _fragment(data):
        _append_lines(path.with_name(path.name + TORN), [{"at": _now(), "bytes": len(fragment), "fragment": fragment.decode("utf-8", "backslashreplace")}])
        os.ftruncate(descriptor, len(data) - len(fragment))
    else:
        os.write(descriptor, b"\n")


def _append_lines(path: Path, values: Iterable[Mapping[str, Any]]) -> None:
    """Records appended, a line each, on the disk when this returns. One writer at a time (the file's lock, which a kill
    gives back): the end of the file is then never another writer's record on its way."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        _mend_end(path, stream.fileno())
        for value in values:
            stream.write(json.dumps(dict(value), sort_keys=True, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def _whole_lines(path: Path) -> list[str]:
    """The lines of a file as written, each with its end, without what a cut write left there (:func:`_fragment`). A line ends
    at a newline alone. Reading changes nothing: the next append sets the fragment aside."""
    if not path.is_file():
        return []
    data = path.read_bytes()
    with io.TextIOWrapper(io.BytesIO(data[: len(data) - len(_fragment(data))]), encoding="utf-8") as stream:
        return list(stream)


def _read_lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in _whole_lines(path) if line.strip()]


def episode_runs(runs: Iterable[Mapping[str, Any]], named: Iterable[str] = ()) -> list[str]:
    """The runs of an experiment that were episodes of it, each once: not a control on file used again (``reused``: no
    episode was made for it), not a run already ``named`` elsewhere."""
    seen, told = set(named), []
    for run in runs:
        name = run.get("run")
        if name not in seen and not run.get("reused"):
            told.append(name)
            seen.add(name)
    return told


def episodes_of(record: Mapping[str, Any], named: Iterable[str] = ()) -> dict[str, Any]:
    """The episodes an experiment took, right for a record of any release: ``{"episodes", "recorded", "runs", "note"}``.

    In 1.0 a gate's second write put its own count over the first's while the runs of both were kept. So where the
    count on record and the record's runs disagree, the runs are counted (``note`` says it; None when they agree). A
    count above the runs stands: an episode was charged whose run is not named. ``named``: the runs that earlier
    experiments name (1.0 did not mark a control it used again). Reads only; no record is ever corrected in place."""
    costs = record.get("costs") or {}
    held, runs = costs.get("episodes"), len(episode_runs(record.get("runs") or (), named))
    known = runs + int(costs.get("episodes_unscored") or 0)
    if held is None:
        return {"episodes": known, "recorded": None, "runs": runs, "note": f"the record held no count; its runs are {runs}" if runs else None}
    held = int(held)
    note = None
    if held < known:
        note = f"a record written by 1.0 held {held}; its runs are {runs}"
    elif held > known:
        note = f"a record written by 1.0 held {held}; its runs are {runs}: {held - runs} charged with no run named"
    return {"episodes": max(held, known), "recorded": held, "runs": runs, "note": note}


def _add_costs(held: Mapping[str, Any], spent: Mapping[str, Any]) -> dict[str, Any]:
    """What a record's costs are after a write that spent ``spent`` (:data:`COSTS_ADDED`)."""
    told = dict(held)
    for key in COSTS_ADDED:
        if key in spent:
            told[key] = (told.get(key) or 0) + spent[key]
    if COSTS_ADDED_BY_PHASE in spent:
        phases = dict(held.get(COSTS_ADDED_BY_PHASE) or ({"working": held["episodes"]} if held.get("episodes") else {}))  # 1.0 kept one number
        for phase, episodes in spent[COSTS_ADDED_BY_PHASE].items():
            phases[phase] = phases.get(phase, 0) + episodes
        told[COSTS_ADDED_BY_PHASE] = phases
    return told


def _small(value: Any, limit: int = 2000) -> Any:
    """What of an argument the round's log keeps: the value itself when short, else its size."""
    text = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
    return value if len(text) <= limit else {"omitted_chars": len(text)}


class Store:
    """The store in a directory (see the module's text). ``round``: the round writes are logged under (:meth:`begin_round`)."""

    def __init__(self, directory: Path | str, *, round: str | None = None, clock: Callable[[], str] | None = None) -> None:
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.round = round or ROUND_HOST
        self._clock = clock or _now
        self._entries_cache: dict[str, dict[str, Any]] | None = None

    # ------------------------------------------------------------------------------- paths and meta
    def _path(self, *parts: str) -> Path:
        return self.dir.joinpath(*parts)

    def _meta(self) -> dict[str, Any]:
        return _read_json(self._path("meta.json"), {"tasks": [], "next": {}})

    def _next_id(self, meta: dict[str, Any], prefix: str, width: int) -> str:
        number = int(meta["next"].get(prefix, 1))
        meta["next"][prefix] = number + 1
        return f"{prefix}{number:0{width}d}"

    def _log(self, op: str, by: str, args: Mapping[str, Any], result: Any = None) -> None:
        line = {"at": self._clock(), "round": self.round, "op": op, "by": by, "args": _small(dict(args))}
        if result is not None:
            line["result"] = _small(result)
        _append_lines(self._path("rounds", f"{slug(self.round) if self.round != ROUND_HOST else ROUND_HOST}.jsonl"), [line])

    @staticmethod
    def _writer(by: str, findings: list[str], *, host_only: bool = False) -> None:
        if by not in WRITERS:
            findings.append(f"`by` is one of {', '.join(WRITERS)}, not `{by}`")
        elif host_only and by != "host":
            findings.append("only the Host writes this; a session never does")

    @staticmethod
    def _raise(findings: list[str]) -> None:
        if findings:
            raise StoreError(findings)

    def begin_round(self, name: str) -> None:
        """Writes from now on are logged under the round ``name`` (a task's name)."""
        slug(name)
        self.round = name
        self._log("begin_round", "host", {"round": name})

    # ------------------------------------------------------------------------------- tasks
    def tasks(self) -> list[str]:
        """The tasks the store knows, in the campaign's order (the order they were added)."""
        return list(self._meta()["tasks"])

    def add_task(self, task: str, *, by: str = "host") -> None:
        findings: list[str] = []
        self._writer(by, findings, host_only=True)
        try:
            slug(task)
        except StoreError as error:
            findings += error.findings
        self._raise(findings)
        meta = self._meta()
        if task not in meta["tasks"]:
            meta["tasks"].append(task)
            _write_json(self._path("meta.json"), meta)
            self._log("add_task", by, {"task": task})

    def task_index(self, task: str) -> int:
        """The place of a task in the campaign's order; a task the store does not know comes after every known one."""
        tasks = self.tasks()
        return tasks.index(task) if task in tasks else len(tasks)

    # ------------------------------------------------------------------------------- units
    def units(self, task: str) -> list[dict[str, Any]]:
        told = _read_json(self._path("units", f"{slug(task)}.json"), None)
        return [] if told is None else list(told["units"])

    def units_record(self, task: str) -> dict[str, Any] | None:
        return _read_json(self._path("units", f"{slug(task)}.json"), None)

    def claims(self, task: str) -> list[dict[str, Any]]:
        """The conditions and effects of the task's own skills, as units (none but under ``curator.planning_view: claims``)."""
        return list((_read_json(self._path("claims", f"{slug(task)}.json"), None) or {"units": ()})["units"])

    def unit(self, ref: str) -> dict[str, Any]:
        task, _, name = str(ref).rpartition(":")
        for unit in (self.claims(task) if "/" in name else self.units(task)) if task else ():
            if unit["ref"] == ref:
                return unit
        raise KeyError(ref)

    def put_units(self, task: str, units: Sequence[Mapping[str, Any]], *, program: str | None, by: str = "host", folder: str = "units") -> None:
        """The units of a task's frozen program (Host). A disposition already recorded on a unit of the same ref is kept.
        ``folder`` ``claims``: its claims, kept beside them."""
        kinds, known = (UNIT_KINDS, self.units) if folder == "units" else (CLAIM_KINDS, self.claims)
        findings: list[str] = []
        self._writer(by, findings, host_only=True)
        refs = [unit.get("ref") for unit in units]
        if len(set(refs)) != len(refs):
            findings.append("a unit is listed twice")
        for unit in units:
            where = f"unit `{unit.get('ref')}`"
            if unit.get("task") != task or unit.get("ref") != f"{task}:{unit.get('name')}":
                findings.append(f"{where}: its ref is `<task>:<name>` of this task")
            if unit.get("kind") not in kinds:
                findings.append(f"{where}: kind is one of {', '.join(kinds)}")
            if type(unit.get("lines")) is not int or unit["lines"] < 0:
                findings.append(f"{where}: lines is a count")
            if not (isinstance(unit.get("source_sha256"), str) and _SHA.fullmatch(unit["source_sha256"])):
                findings.append(f"{where}: source_sha256 is a sha256")
            if not isinstance(unit.get("interface"), Mapping):
                findings.append(f"{where}: interface is an object")
            if not isinstance(unit.get("executed_in"), list):
                findings.append(f"{where}: executed_in is a list of runs")
        self._raise(findings)
        self.add_task(task, by="host")
        before = {unit["ref"]: unit.get("disposition") for unit in known(task)}
        kept = [{**dict(unit), "disposition": unit.get("disposition") or before.get(unit["ref"])} for unit in units]
        _write_json(self._path(folder, f"{slug(task)}.json"), {"task": task, "program": program, "at": self._clock(), "units": kept})
        self._log(f"put_{folder}", by, {"task": task, "program": program, "units": len(kept)})

    def dispose(self, ref: str, what: str, *, ground: str | None = None, why: str = "", records: Sequence[str] = (), target: str | None = None, by: str = "curator",
                findings: Sequence[str] = ()) -> dict[str, Any]:
        """A disposition of a unit: ``keep_local`` (with ``ground`` shown or judged), ``covered_by`` / ``lifted`` (an entry), ``hypothesis`` (an id).

        ``shown`` needs at least one record (a run or a row that shows the incompatibility). The record is the
        Curator's; the store checks only its form and that what it names exists. ``findings``: what the caller found
        before the call; they are told with the store's own, and nothing is written when there is any.
        """
        findings = list(findings)
        self._writer(by, findings)
        try:
            unit = self.unit(ref)
        except KeyError:
            findings.append(f"no unit `{ref}`")
            unit = None
        if what not in DISPOSITIONS:
            findings.append(f"a disposition is one of {', '.join(DISPOSITIONS)}")
        if what == "keep_local":
            if ground not in GROUNDS:
                findings.append(f"`keep_local` says its ground: {' or '.join(GROUNDS)}")
            if ground == "shown" and not records:
                findings.append("a ground marked `shown` cites the run or the row that shows it")
            if not isinstance(why, str) or not why.strip():
                findings.append("`keep_local` says why in a sentence")
        elif what in ("covered_by", "lifted"):
            if target is None or self._entry_or_none(target) is None:
                findings.append(f"`{what}` names an entry of the store")
        elif what == "hypothesis":
            if target is None or not self._path("hypotheses", f"{target}.json").is_file():
                findings.append("`hypothesis` names a hypothesis of the store")
        for record in records:
            if not isinstance(record, str) or not record:
                findings.append("a record is named by a text (a run, a row id)")
            elif _ROW_ID.fullmatch(record) and self.row_or_none(record) is None:
                findings.append(f"no row `{record}`")
        self._raise(findings)
        assert unit is not None
        # ``of`` (Friday 1.0.1): the code the unit had when it was decided. `put_units` keeps a disposition by the unit's ref, so
        # after a revision of the task's program this is what tells a decision made on other code from one made on this code.
        disposition = {"what": what, "ref": target, "ground": ground, "why": why, "records": list(records), "round": self.round, "by": by, "at": self._clock(),
                       "of": unit.get("source_sha256")}
        task, folder = unit["task"], "claims" if unit["kind"] in CLAIM_KINDS else "units"
        told = _read_json(self._path(folder, f"{slug(task)}.json"))
        for item in told["units"]:
            if item["ref"] == ref:
                if item.get("disposition"):
                    self._keep_replaced(folder, slug(task), ref, item["disposition"], item["disposition"].get("round"))
                item["disposition"] = disposition
        _write_json(self._path(folder, f"{slug(task)}.json"), told)
        self._log("dispose", by, {"unit": ref, **{k: v for k, v in disposition.items() if k not in ("at", "round", "by")}})
        return disposition

    def _keep_replaced(self, kind: str, name: str, key: str, record: Any, made_in: Any) -> None:
        """Keep the form of ``record`` that this round is about to replace, once a round: the form that stood when the last
        round ended (what changed within one round is in that round's log)."""
        path = self._path("earlier", kind, f"{name}.jsonl")
        if made_in == self.round or any(line["key"] == key and line["replaced_in"] == self.round for line in _read_lines(path)):
            return
        _append_lines(path, [{"key": key, "replaced_in": self.round, "replaced_at": self._clock(), "record": record}])

    # ------------------------------------------------------------------------------- hypotheses
    def hypotheses(self) -> list[dict[str, Any]]:
        return [_read_json(path) for path in sorted(self._path("hypotheses").glob("H*.json"))]

    def hypothesis(self, hid: str) -> dict[str, Any]:
        told = _read_json(self._path("hypotheses", f"{hid}.json"))
        if told is None:
            raise KeyError(hid)
        return told

    def _needs_findings(self, needs: Any) -> list[str]:
        findings: list[str] = []
        if not isinstance(needs, list):
            return ["`needs` is a list of predicates"]
        for item in needs:
            if not isinstance(item, Mapping) or item.get("what") not in NEEDS:
                findings.append(f"a need is an object whose `what` is one of {', '.join(NEEDS)}")
                continue
            what = item["what"]
            if what == "entry_state" and (self._entry_or_none(str(item.get("entry"))) is None or not isinstance(item.get("at_least"), str)):
                findings.append("`entry_state` names an entry of the store and a state `at_least`")
            if what == "eligible_starts" and (not isinstance(item.get("task"), str) or type(item.get("at_least")) is not int):
                findings.append("`eligible_starts` names a task and a count `at_least`")
            if what == "anchors_in_tasks" and type(item.get("at_least")) is not int:
                findings.append("`anchors_in_tasks` gives a count `at_least`")
            if what == "executed" and (not isinstance(item.get("unit"), str) or type(item.get("runs_at_least")) is not int):
                findings.append("`executed` names a unit and a count `runs_at_least`")
            if what == "other" and not (isinstance(item.get("text"), str) and item["text"].strip()):
                findings.append("`other` says what in a sentence")
        return findings

    def _on_claims(self, anchors: Any) -> bool:
        """Whether one of the anchors is a claim, which makes the hypothesis one of the kind :data:`ON_CLAIMS`."""
        for ref in anchors if isinstance(anchors, list) else ():
            try:
                if self.unit(ref)["kind"] in CLAIM_KINDS:
                    return True
            except (KeyError, StoreError):
                continue
        return False

    def _hypothesis_findings(self, told: Mapping[str, Any], *, partial: bool = False) -> list[str]:
        findings: list[str] = []
        if not partial or "title" in told:
            if not (isinstance(told.get("title"), str) and told["title"].strip()):
                findings.append("a hypothesis has a title")
        if not partial or "kind" in told:
            if told.get("kind") not in HYPOTHESIS_KINDS and not self._on_claims(told.get("anchors")):
                findings.append(f"its kind is one of {', '.join(HYPOTHESIS_KINDS)}")
        if not partial or "anchors" in told:
            anchors = told.get("anchors")
            if not isinstance(anchors, list) or not anchors:
                findings.append("a hypothesis rests on at least one unit (`anchors`)")
            else:
                for ref in anchors:
                    try:
                        unit = self.unit(ref)
                    except KeyError:
                        findings.append(f"no unit `{ref}`")
                        continue
                    if not unit.get("executed_in"):
                        findings.append(f"`{ref}` was {'evaluated in no run this view reads' if unit['kind'] in CLAIM_KINDS else 'executed in no run on record'}: an anchor is a unit that ran")
        if not partial or "refuted_by" in told:
            if not (isinstance(told.get("refuted_by"), str) and told["refuted_by"].strip()):
                findings.append("a hypothesis says what would refute it (`refuted_by`)")
        if not partial or "needs" in told:
            findings += self._needs_findings(told.get("needs", []))
        for item in told.get("caller_supplies") or ():
            if not isinstance(item, Mapping) or item.get("class") not in DIFFERENCE_CLASSES:
                findings.append(f"each `caller_supplies` item has a class of {', '.join(DIFFERENCE_CLASSES)}")
            elif item["class"] == "separate" and not item.get("shown_by"):
                findings.append("a difference that separates the units is said only where code or a run shows it (`shown_by`)")
        if "reopen_if" in told and told["reopen_if"] is not None:
            reopen = told["reopen_if"]
            if isinstance(reopen, list):
                findings += self._needs_findings(reopen)
            elif not isinstance(reopen, str):
                findings.append("`reopen_if` is a list of predicates or a sentence")
        return findings

    def state_hypothesis(self, told: Mapping[str, Any], *, by: str = "curator") -> dict[str, Any]:
        """A new hypothesis (T1). Returns it with its id; held or ready is the Host's reading of its ``needs`` (states.py)."""
        findings: list[str] = []
        self._writer(by, findings)
        findings += self._hypothesis_findings(told)
        self._raise(findings)
        meta = self._meta()
        hid = self._next_id(meta, "H", 4)
        record = {
            "id": hid, "title": told["title"], "kind": ON_CLAIMS if self._on_claims(told["anchors"]) else told["kind"], "status": "open", "anchors": list(told["anchors"]),
            "entry_sketch": told.get("entry_sketch"), "caller_supplies": list(told.get("caller_supplies") or ()), "refuted_by": told["refuted_by"],
            "needs": list(told.get("needs") or ()), "standing_query": None, "reopen_if": told.get("reopen_if"),
            "history": [{"round": self.round, "what": "stated", "why": told.get("why", ""), "records": list(told.get("records") or ()), "by": by}],
            "realised_as": None, "stated_at": self._clock(), "stated_in": self.round,
        }
        _write_json(self._path("hypotheses", f"{hid}.json"), record)
        _write_json(self._path("meta.json"), meta)
        self._log("state_hypothesis", by, {"id": hid, "title": record["title"], "kind": record["kind"], "anchors": record["anchors"]}, {"id": hid})
        return record

    def update_hypothesis(self, hid: str, patch: Mapping[str, Any], *, why: str = "", records: Sequence[str] = (), by: str = "curator") -> dict[str, Any]:
        """Change a hypothesis: ``add_anchors``, ``needs``, ``refuted_by``, ``entry_sketch``, ``caller_supplies``, ``reopen_if``,
        ``withdraw`` (true, with ``why``), ``realised_as`` (an entry id). Every change is kept in its history."""
        findings: list[str] = []
        self._writer(by, findings)
        try:
            record = self.hypothesis(hid)
        except KeyError:
            self._raise([f"no hypothesis `{hid}`"])
        allowed = {"add_anchors", "needs", "refuted_by", "entry_sketch", "caller_supplies", "reopen_if", "withdraw", "realised_as", "title", "reopen"}
        extra = sorted(set(patch) - allowed)
        if extra:
            findings.append(f"a hypothesis cannot be changed in {', '.join(extra)}; it can in {', '.join(sorted(allowed))}")
        if record["status"] != "open" and not patch.get("reopen") and set(patch) - {"reopen_if"}:
            findings.append(f"the hypothesis is {record['status']}: only `reopen_if` can be changed, or it is reopened (`reopen`, citing a run the decision was not made on)")
        if patch.get("reopen") and (record["status"] != "withdrawn" or not records):
            findings.append("only a withdrawn hypothesis is reopened, and a reopening cites a run the decision was not made on")
        candidate = dict(record)
        if patch.get("reopen"):
            candidate["status"] = "open"
        if "add_anchors" in patch:
            added = list(patch["add_anchors"]) if isinstance(patch["add_anchors"], list) else []
            if not added:
                findings.append("`add_anchors` is a list of units")
            candidate["anchors"] = [*record["anchors"], *[ref for ref in added if ref not in record["anchors"]]]
            candidate["kind"] = ON_CLAIMS if self._on_claims(candidate["anchors"]) else record["kind"]
        for key in ("needs", "refuted_by", "entry_sketch", "caller_supplies", "reopen_if", "title"):
            if key in patch:
                candidate[key] = patch[key]
        findings += self._hypothesis_findings(candidate, partial=False)
        if patch.get("withdraw") and not (isinstance(why, str) and why.strip()):
            findings.append("a withdrawal says why")
        if "realised_as" in patch and self._entry_or_none(str(patch["realised_as"])) is None:
            findings.append("`realised_as` names an entry of the store")
        self._raise(findings)
        if patch.get("withdraw"):
            candidate["status"] = "withdrawn"
        if "realised_as" in patch:
            candidate["status"], candidate["realised_as"] = "realised", patch["realised_as"]
        candidate["history"] = [*record["history"], {"round": self.round, "what": sorted(patch), "why": why, "records": list(records), "by": by}]
        self._keep_replaced("hypotheses", hid, hid, record, record["history"][-1]["round"])
        _write_json(self._path("hypotheses", f"{hid}.json"), candidate)
        self._log("update_hypothesis", by, {"id": hid, "patch": dict(patch), "why": why})
        if "add_anchors" in patch:
            self.append_event({"kind": "new_anchor", "item": hid, "anchors": [ref for ref in candidate["anchors"] if ref not in record["anchors"]], "blocking": False})
        return candidate

    # ------------------------------------------------------------------------------- entries and versions
    def _load_entries(self) -> dict[str, dict[str, Any]]:
        if self._entries_cache is None:
            self._entries_cache = {path.stem: _read_json(path) for path in sorted(self._path("entries").glob("E*.json"))}
        return self._entries_cache

    def _save_entry(self, entry: dict[str, Any]) -> None:
        _write_json(self._path("entries", f"{entry['id']}.json"), entry)
        self._load_entries()[entry["id"]] = entry

    def entries(self) -> list[dict[str, Any]]:
        return [dict(entry) for entry in self._load_entries().values()]

    def _entry_or_none(self, eid: str) -> dict[str, Any] | None:
        return self._load_entries().get(eid)

    def entry(self, eid: str) -> dict[str, Any]:
        found = self._entry_or_none(eid)
        if found is None:
            raise KeyError(eid)
        return dict(found)

    def entry_by_name(self, name: str) -> dict[str, Any] | None:
        """The entry a library name belongs to (a name is unique in the library's namespace)."""
        for entry in self._load_entries().values():
            if entry["name"] == name:
                return dict(entry)
        return None

    def create_entry(self, *, name: str, kind: str, contract: Mapping[str, Any] | None = None, source_tasks: Sequence[str] = (), hypothesis: str | None = None, by: str = "curator") -> dict[str, Any]:
        findings: list[str] = []
        self._writer(by, findings)
        if not (isinstance(name, str) and _NAME.fullmatch(name)):
            findings.append("an entry's name is an identifier")
        elif self.entry_by_name(name) is not None:
            findings.append(f"the library already has an entry named `{name}`")
        if kind not in ENTRY_KINDS:
            findings.append(f"its kind is one of {', '.join(ENTRY_KINDS)}")
        if hypothesis is not None and not self._path("hypotheses", f"{hypothesis}.json").is_file():
            findings.append(f"no hypothesis `{hypothesis}`")
        findings += self._contract_findings(contract)
        self._raise(findings)
        meta = self._meta()
        eid = self._next_id(meta, "E", 4)
        at = self._clock()
        entry = {
            "id": eid, "name": name, "kind": kind, "versions": [], "contract": dict(contract or {}), "scope": [], "source_tasks": list(source_tasks),
            "copies": [], "hypothesis": hypothesis, "withdrawn": None, "state": None, "state_history": [], "created_in": self.round, "created_at": at, "by": by,
            "contract_history": [{"contract": dict(contract), "set_in": self.round, "set_at": at, "by": by, "why": "made with the entry"}] if contract else [],
        }
        self._save_entry(entry)
        _write_json(self._path("meta.json"), meta)
        self._log("create_entry", by, {"id": eid, "name": name, "kind": kind, "source_tasks": list(source_tasks)}, {"id": eid})
        return dict(entry)

    @staticmethod
    def _contract_findings(contract: Mapping[str, Any] | None) -> list[str]:
        if contract is None:
            return []
        findings: list[str] = []
        allowed = {"when_needed", "responsibility", "caller_decides", "returns"}
        extra = sorted(set(contract) - allowed)
        if extra:
            findings.append(f"a contract has {', '.join(sorted(allowed))}; not {', '.join(extra)}")
        return findings + returns_findings(contract.get("returns"))

    def set_contract(self, eid: str, contract: Mapping[str, Any], *, by: str = "curator", why: str | None = None) -> dict[str, Any]:
        """The documentation of an entry: it keeps the version and its rows (C2 §3.5). Every contract the entry had is
        kept in ``contract_history``, the whole contract after each change with when, by whom and why (``why``)."""
        findings: list[str] = []
        self._writer(by, findings)
        entry = self._entry_or_none(eid)
        if entry is None:
            findings.append(f"no entry `{eid}`")
        findings += self._contract_findings(contract)
        self._raise(findings)
        entry = dict(entry)
        before = dict(entry["contract"])
        entry["contract"] = {**before, **dict(contract)}
        if entry["contract"] != before:
            history = list(entry.get("contract_history") or ())
            if not history and before:  # an entry written before the history was kept: its first contract, when it is not known
                history.append({"contract": before, "set_in": None, "set_at": None, "by": None, "why": None})
            entry["contract_history"] = [*history, {"contract": dict(entry["contract"]), "set_in": self.round, "set_at": self._clock(), "by": by, "why": why}]
        self._save_entry(entry)
        self._log("set_contract", by, {"id": eid, "contract": dict(contract), "why": why})
        return dict(entry)

    def add_version(
        self, eid: str, *, version: str, functions: Mapping[str, str], lines: int = 0, function_lines: Mapping[str, int] | None = None, catalog: Mapping[str, Any] | None = None,
        depends_on: Sequence[str] = (), origin: Mapping[str, Any] | None = None, status: str = "draft", inherits: str | None = None, by: str = "curator",
    ) -> dict[str, Any]:
        """A version of an entry: the content hash of its closure (``function_sha256`` / ``implementation_sha256``).

        ``status``: ``draft`` (the Curator's code, not yet gated), ``observed`` (the Host met it in a run and no one
        registered it). A version already registered is returned as it is. A new version starts without evidence.
        """
        findings: list[str] = []
        self._writer(by, findings)
        entry = self._entry_or_none(eid)
        if entry is None:
            findings.append(f"no entry `{eid}`")
        if not (isinstance(version, str) and _SHA.fullmatch(version)):
            findings.append("a version is the sha256 of the entry's closure")
        if not isinstance(functions, Mapping) or not all(isinstance(k, str) and isinstance(v, str) for k, v in functions.items()):
            findings.append("`functions` maps a name to its sha256")
        if status not in ("draft", "observed"):
            findings.append("a version is added as `draft` or `observed`; it is published by the gate")
        if entry is not None and entry["kind"] == "skill" and catalog is None and status == "draft":
            findings.append("a skill's version carries its catalog entry (its five parts)")
        for other in depends_on:
            if self._entry_or_none(other) is None:
                findings.append(f"no entry `{other}` to depend on")
        if inherits is not None and entry is not None and not any(item["version"] == inherits for item in entry["versions"]):
            findings.append(f"`{eid}` has no version `{inherits[:12]}` to inherit from")
        self._raise(findings)
        entry = dict(entry)
        for item in entry["versions"]:
            if item["version"] == version:
                return dict(item)
        record = {
            "version": version, "ordinal": len(entry["versions"]) + 1, "functions": dict(functions), "lines": int(lines), "function_lines": dict(function_lines or {}),
            "catalog": None if catalog is None else dict(catalog), "depends_on": list(depends_on), "from": dict(origin or {}), "status": status, "inherits": inherits,
            "published_at": None, "published_by": None, "superseded_by": None, "added_in": self.round, "added_at": self._clock(),
        }
        entry["versions"] = [*entry["versions"], record]
        self._save_entry(entry)
        self._log("add_version", by, {"id": eid, "version": version, "ordinal": record["ordinal"], "status": status, "inherits": inherits, "functions": sorted(functions)})
        if len(entry["versions"]) > 1:
            self.append_event({"kind": "new_version", "entry": eid, "version": version, "blocking": False})
        return dict(record)

    def version(self, eid: str, version: str | None = None) -> dict[str, Any]:
        """One version of an entry; without ``version``, the version the entry is read by (:meth:`current_version`)."""
        entry = self.entry(eid)
        if version is None:
            current = self.current_version(eid)
            if current is None:
                raise KeyError(f"{eid} has no version")
            return current
        for item in entry["versions"]:
            if item["version"] == version or f"v{item['ordinal']}" == version:
                return dict(item)
        raise KeyError(f"{eid}@{version}")

    def current_version(self, eid: str) -> dict[str, Any] | None:
        """The version an entry is read by: the last published one not superseded; else the last draft or observed one; else None."""
        entry = self.entry(eid)
        published = [item for item in entry["versions"] if item["status"] == "published"]
        if published:
            return dict(published[-1])
        open_ = [item for item in entry["versions"] if item["status"] in ("draft", "observed")]
        return dict(open_[-1]) if open_ else None

    def _set_version_status(self, eid: str, version: str, **changes: Any) -> dict[str, Any]:
        entry = dict(self.entry(eid))
        versions = []
        for item in entry["versions"]:
            versions.append({**item, **changes} if item["version"] == version else item)
        entry["versions"] = versions
        self._save_entry(entry)
        return entry

    def publish_version(self, eid: str, version: str, *, experiment: str | None, by: str = "host") -> dict[str, Any]:
        """The gate passed (or a regression did): the version is offered. An earlier published version is superseded.
        A version already published is left as it is: nothing is written again."""
        findings: list[str] = []
        self._writer(by, findings, host_only=True)
        try:
            record = self.version(eid, version)
        except KeyError:
            self._raise([*findings, f"no version `{version[:12]}` of `{eid}`"])
        if record["status"] not in ("draft", "observed", "published"):
            findings.append(f"the version is {record['status']}: only a draft is published")
        if experiment is not None:
            try:
                told = self.experiment(experiment)
                if told.get("outcome") != "passed":
                    findings.append(f"experiment `{experiment}` did not pass")
            except KeyError:
                findings.append(f"no experiment `{experiment}`")
        self._raise(findings)
        if record["status"] == "published":
            return record
        for item in self.entry(eid)["versions"]:
            if item["status"] == "published" and item["version"] != version:
                self._set_version_status(eid, item["version"], status="superseded", superseded_by=version)
        self._set_version_status(eid, version, status="published", published_at=self.round, published_by=experiment)
        self._log("publish_version", by, {"id": eid, "version": version, "experiment": experiment})
        return self.version(eid, version)

    def reject_version(self, eid: str, version: str, *, why: str, by: str = "host") -> dict[str, Any]:
        """A version that failed its gate after the repair, or its regression (T5, C2 §3.5): it is not offered."""
        findings: list[str] = []
        self._writer(by, findings, host_only=True)
        try:
            self.version(eid, version)
        except KeyError:
            findings.append(f"no version `{version[:12]}` of `{eid}`")
        if not (isinstance(why, str) and why.strip()):
            findings.append("a rejection says why")
        self._raise(findings)
        self._set_version_status(eid, version, status="rejected", rejected_why=why, rejected_in=self.round)
        self._log("reject_version", by, {"id": eid, "version": version, "why": why})
        return self.version(eid, version)

    def withdraw_entry(self, eid: str, *, why: str, records: Sequence[str], by: str = "curator") -> dict[str, Any]:
        """A withdrawal (T5, T7, T8): the entry is no longer offered; its rows and history stay."""
        findings: list[str] = []
        self._writer(by, findings)
        if self._entry_or_none(eid) is None:
            findings.append(f"no entry `{eid}`")
        if not (isinstance(why, str) and why.strip()):
            findings.append("a withdrawal says why")
        self._raise(findings)
        entry = dict(self.entry(eid))
        entry["withdrawn"] = {"round": self.round, "why": why, "records": list(records), "by": by}
        self._save_entry(entry)
        self._log("withdraw_entry", by, {"id": eid, "why": why, "records": list(records)})
        return entry

    def add_copy(self, eid: str, *, task: str, copy_id: str, role: str, bundle: str | None, by: str = "host") -> dict[str, Any]:
        """A copy of a task's program that uses the entry (the mechanical lift, an adoption)."""
        findings: list[str] = []
        self._writer(by, findings)
        if self._entry_or_none(eid) is None:
            findings.append(f"no entry `{eid}`")
        if role not in COPY_ROLES:
            findings.append(f"a copy's role is one of {', '.join(COPY_ROLES)}")
        self._raise(findings)
        entry = dict(self.entry(eid))
        entry["copies"] = [*entry["copies"], {"task": task, "id": copy_id, "role": role, "bundle": bundle, "round": self.round}]
        self._save_entry(entry)
        self._log("add_copy", by, {"id": eid, "task": task, "copy": copy_id, "role": role, "bundle": bundle})
        return entry

    def set_state(self, eid: str, state: Mapping[str, Any], *, by: str = "host") -> None:
        """The derived state of an entry. Host only: written by :func:`friday_one.curation.states.derive_all`."""
        findings: list[str] = []
        self._writer(by, findings, host_only=True)
        if self._entry_or_none(eid) is None:
            findings.append(f"no entry `{eid}`")
        self._raise(findings)
        entry = dict(self.entry(eid))
        previous = entry.get("state") or {}
        entry["state"] = dict(state)
        changed = (previous.get("state"), previous.get("version"), previous.get("reason")) != (state.get("state"), state.get("version"), state.get("reason"))
        if changed:
            entry["state_history"] = [*entry.get("state_history", []), {"round": self.round, "at": self._clock(), **{k: state.get(k) for k in ("state", "substate", "reason", "version", "route")}}]
        self._save_entry(entry)
        if changed:
            self._log("set_state", by, {"id": eid, **{k: state.get(k) for k in ("state", "substate", "reason", "version", "route")}})

    # ------------------------------------------------------------------------------- scope: one representation
    def scope_type(self, eid: str, rows: Sequence[Any]) -> tuple[str, list[str], list[dict[str, str]]]:
        """The type of a scope sentence citing ``rows``: ``shown`` when it cites rows and every cited row exists, is a row
        of this entry, and has the polarity it is cited for (a bare id is cited for ``+``; ``{"row", "polarity"}`` for
        another; a row marked ``attributed_elsewhere`` reads ``0``); ``stated`` when it cites none. Returns the type, the
        findings (a cited row that is missing or of another polarity), and the citations in one form."""
        findings: list[str] = []
        cited: list[dict[str, str]] = []
        for item in rows:
            if isinstance(item, str):
                row_id, needs = item, "+"
            elif isinstance(item, Mapping) and isinstance(item.get("row"), str) and item.get("polarity") in POLARITIES:
                row_id, needs = item["row"], item["polarity"]
            else:
                findings.append("a cited row is its id, or {row, polarity}")
                continue
            row = self.row_or_none(row_id)
            if row is None:
                findings.append(f"no row `{row_id}`")
                continue
            if row["entry"] != eid:
                findings.append(f"`{row_id}` is a row of `{row['entry']}`, not of `{eid}`")
                continue
            have = self.effective_polarity(row)
            if have != needs:
                findings.append(f"`{row_id}` reads `{have}`, not `{needs}`")
                continue
            cited.append({"row": row_id, "polarity": needs})
        return ("shown" if cited and not findings else "stated"), findings, cited

    def add_scope(self, eid: str, text: str, rows: Sequence[Any] = (), *, by: str = "curator", narrows: str | None = None) -> dict[str, Any]:
        """A scope sentence, with the rows it rests on; its type (``shown`` / ``stated``) is computed here. ``narrows``: the event it disposes of."""
        findings: list[str] = []
        self._writer(by, findings)
        if self._entry_or_none(eid) is None:
            self._raise([*findings, f"no entry `{eid}`"])
        if not (isinstance(text, str) and text.strip()):
            findings.append("a scope sentence is a text")
        kind, cited_findings, cited = self.scope_type(eid, rows)
        findings += cited_findings
        self._raise(findings)
        entry = dict(self.entry(eid))
        number = 1 + max((int(item["id"][1:]) for item in entry["scope"]), default=0)
        item = {"id": f"S{number}", "text": text, "rows": cited, "type": kind, "added_in": self.round, "added_at": self._clock(), "withdrawn_in": None, "by": by, "narrows": narrows}
        entry["scope"] = [*entry["scope"], item]
        self._save_entry(entry)
        self._log("add_scope", by, {"id": eid, "scope": item["id"], "text": text, "rows": cited, "type": kind})
        return item

    def withdraw_scope(self, eid: str, scope_id: str, *, why: str, by: str = "curator") -> dict[str, Any]:
        findings: list[str] = []
        self._writer(by, findings)
        entry = self._entry_or_none(eid)
        if entry is None or not any(item["id"] == scope_id for item in entry["scope"]):
            findings.append(f"no scope sentence `{scope_id}` of `{eid}`")
        if not (isinstance(why, str) and why.strip()):
            findings.append("a withdrawal says why")
        self._raise(findings)
        entry = dict(entry)
        if any(item["id"] == scope_id and item.get("withdrawn_in") for item in entry["scope"]):
            return dict(entry)  # withdrawn already: when and why stay as they were first written
        entry["scope"] = [{**item, "withdrawn_in": self.round, "withdrawn_at": self._clock(), "withdrawn_why": why} if item["id"] == scope_id else item for item in entry["scope"]]
        self._save_entry(entry)
        self._log("withdraw_scope", by, {"id": eid, "scope": scope_id, "why": why})
        return dict(entry)

    def scope(self, eid: str, *, include_withdrawn: bool = False, version: str | None = None) -> list[dict[str, Any]]:
        """The scope sentences of an entry, each typed anew from its rows as they read now (a mark can unshow one).

        A sentence is the entry's, the rows it cites are of one version of its code. ``version`` names the version it is
        read for: a sentence is then ``shown`` only when that code itself showed it, that is, when every cited row is a row
        of ``version`` or ``version`` has a row of the same claim, from the same start of the same task, that reads the same
        (a regression that ran the new code there wrote it) and, where both rows say for which binding their step was
        executed (``detail.binding``), for the same binding (:func:`friday_one.applicability.same_binding`: a row of
        another length of a pull does not show the sentence again). A sentence whose rows all stand and that this code did
        not show is ``shown_earlier``: of another version, kept, and said so."""
        told = []
        own: dict[tuple[Any, ...], list[Any]] | None = None
        marks = self.marks()

        def again(row: Mapping[str, Any]) -> bool:
            from friday_one.applicability import same_binding  # read only where a sentence cites a row of another version

            bindings = (own or {}).get((row["claim"], row["task"], row.get("start"), self.effective_polarity(row, marks)))
            return bindings is not None and any(same_binding((row.get("detail") or {}).get("binding"), binding) for binding in bindings)

        for item in self.entry(eid)["scope"]:
            if item.get("withdrawn_in") and not include_withdrawn:
                continue
            kind, _findings, cited = self.scope_type(eid, item["rows"])
            if version is not None and kind == "shown":
                rows = [self.row(one["row"]) for one in cited]
                if any(row["version"] != version for row in rows):
                    if own is None:
                        own = {}
                        for row in self.rows(eid, version):
                            own.setdefault((row["claim"], row["task"], row.get("start"), self.effective_polarity(row, marks)), []).append((row.get("detail") or {}).get("binding"))
                    if not all(row["version"] == version or again(row) for row in rows):
                        kind = "shown_earlier"
            told.append({**item, "type": kind, "shown_rows": len(item["rows"]) if kind != "stated" else 0})
        return told

    # ------------------------------------------------------------------------------- the ledger
    def _ledger_file(self, eid: str, version: str) -> Path:
        return self._path("ledger", eid, f"{version}.jsonl")

    def rows(self, eid: str | None = None, version: str | None = None, *, claim: str | None = None, task: str | None = None, run: str | None = None) -> list[dict[str, Any]]:
        """Evidence rows, filtered; each with its id. ``eid`` None: every entry. ``version`` None: every version."""
        entries = [self.entry(eid)] if eid is not None else self.entries()
        found: list[dict[str, Any]] = []
        for entry in entries:
            for item in entry["versions"]:
                if version is not None and item["version"] != version:
                    continue
                for number, row in enumerate(_read_lines(self._ledger_file(entry["id"], item["version"])), start=1):
                    if claim is not None and row["claim"] != claim and not (claim.endswith("(") and row["claim"].startswith(claim)):
                        continue
                    if task is not None and row["task"] != task:
                        continue
                    if run is not None and row["run"] != run:
                        continue
                    found.append({**row, "id": f"{entry['id']}.v{item['ordinal']}.{number}"})
        return found

    def row_or_none(self, row_id: str) -> dict[str, Any] | None:
        match = _ROW_ID.fullmatch(str(row_id))
        if match is None:
            return None
        eid, ordinal, number = match.group(1), int(match.group(2)), int(match.group(3))
        entry = self._entry_or_none(eid)
        if entry is None or not 1 <= ordinal <= len(entry["versions"]):
            return None
        lines = _read_lines(self._ledger_file(eid, entry["versions"][ordinal - 1]["version"]))
        if not 1 <= number <= len(lines):
            return None
        return {**lines[number - 1], "id": row_id}

    def row(self, row_id: str) -> dict[str, Any]:
        found = self.row_or_none(row_id)
        if found is None:
            raise KeyError(row_id)
        return found

    def _row_findings(self, row: Mapping[str, Any]) -> list[str]:
        findings: list[str] = []
        where = f"row {row.get('entry')}/{row.get('claim')}/{row.get('run')}"
        entry = self._entry_or_none(str(row.get("entry")))
        if entry is None:
            return [f"{where}: no entry `{row.get('entry')}`"]
        if not any(item["version"] == row.get("version") for item in entry["versions"]):
            findings.append(f"{where}: `{row.get('entry')}` has no version `{str(row.get('version'))[:12]}`")
        if not (isinstance(row.get("claim"), str) and CLAIM.fullmatch(row["claim"])):
            findings.append(f"{where}: the claim is not one the ledger knows")
        for key, allowed in (("polarity", POLARITIES), ("program_role", PROGRAM_ROLES), ("grade", GRADES), ("independence", INDEPENDENCE)):
            if row.get(key) not in allowed:
                findings.append(f"{where}: {key} is one of {', '.join(allowed)}")
        if row.get("reading", "reading") not in READINGS:
            findings.append(f"{where}: reading is one of {', '.join(READINGS)}")
        for key in ("task", "run"):
            if not (isinstance(row.get(key), str) and row[key]):
                findings.append(f"{where}: `{key}` is a text")
        if not isinstance(row.get("locus"), Mapping):
            findings.append(f"{where}: locus is an object")
        if not isinstance(row.get("read_from"), list):
            findings.append(f"{where}: read_from lists the records it was read from")
        if not (isinstance(row.get("key"), str) and row["key"]):
            findings.append(f"{where}: a row has a key that names what it reads (for idempotent ingest)")
        return findings

    def append_rows(self, rows: Sequence[Mapping[str, Any]], *, by: str = "host") -> list[str]:
        """Append evidence rows (Host only); all validated first. A row whose ``key`` is already in its version's file is
        not written again, so an ingest that is repeated adds nothing. Returns one id per row given, in order: the id of
        the row written, or of the row already there with that key."""
        findings: list[str] = []
        self._writer(by, findings, host_only=True)
        for row in rows:
            findings += self._row_findings(row)
        self._raise(findings)
        ids: list[str | None] = [None] * len(rows)
        grouped: dict[tuple[str, str], list[tuple[int, dict[str, Any]]]] = {}
        for position, row in enumerate(rows):
            grouped.setdefault((row["entry"], row["version"]), []).append((position, {**dict(row), "at": row.get("at") or self._clock(), "round": self.round}))
        written: list[str] = []
        counters = _read_json(self._path("ledger", "counters.json"), {})
        for (eid, version), batch in grouped.items():
            path = self._ledger_file(eid, version)
            existing = _read_lines(path)
            ordinal = self.version(eid, version)["ordinal"]
            known = {row["key"]: f"{eid}.v{ordinal}.{number}" for number, row in enumerate(existing, start=1)}
            fresh = []
            for position, row in batch:
                if row["key"] in known:
                    ids[position] = known[row["key"]]
                    continue
                known[row["key"]] = ids[position] = f"{eid}.v{ordinal}.{len(existing) + len(fresh) + 1}"
                fresh.append(row)
            if not fresh:
                continue
            _append_lines(path, fresh)
            for offset, row in enumerate(fresh, start=len(existing) + 1):
                written.append(f"{eid}.v{ordinal}.{offset}")
                key = "|".join([eid, version, row["claim"], row["task"], row["grade"], role_class(row["program_role"])])
                told = counters.setdefault(key, {"n+": 0, "n-": 0, "n0": 0, "starts": []})
                told[f"n{row['polarity']}"] += 1
                if row.get("start") is not None and row["start"] not in told["starts"]:
                    told["starts"].append(row["start"])
        _write_json(self._path("ledger", "counters.json"), counters)
        if written:
            self._log("append_rows", by, {"rows": len(written), "runs": sorted({row["run"] for row in rows})}, {"first": written[0], "last": written[-1]})
        return [str(item) for item in ids]

    def counters(self, *, effective: bool = True) -> dict[tuple[str, ...], dict[str, Any]]:
        """Per (entry, version, claim, task, grade, role class): ``n+``, ``n-``, ``n0`` and the starts. ``effective``: with
        the marks applied (a row marked ``attributed_elsewhere`` counts as ``0``)."""
        raw = _read_json(self._path("ledger", "counters.json"), {})
        told = {tuple(key.split("|")): {**value, "starts": list(value["starts"])} for key, value in raw.items()}
        if effective:
            for row_id, marks in self.marks().items():
                if not any(mark["mark"] == "attributed_elsewhere" for mark in marks):
                    continue
                row = self.row_or_none(row_id)
                if row is None or row["polarity"] == "0":
                    continue
                key = (row["entry"], row["version"], row["claim"], row["task"], row["grade"], role_class(row["program_role"]))
                if key in told:
                    told[key][f"n{row['polarity']}"] -= 1
                    told[key]["n0"] += 1
        return told

    def marks(self) -> dict[str, list[dict[str, Any]]]:
        told: dict[str, list[dict[str, Any]]] = {}
        for mark in _read_lines(self._path("ledger", "marks.jsonl")):
            told.setdefault(mark["row"], []).append(mark)
        return told

    def effective_polarity(self, row: Mapping[str, Any], marks: Mapping[str, list[dict[str, Any]]] | None = None) -> str:
        """A row's polarity as it reads now: ``0`` when it was marked ``attributed_elsewhere``."""
        told = (marks if marks is not None else self.marks()).get(str(row.get("id")), ())
        return "0" if any(mark["mark"] == "attributed_elsewhere" for mark in told) else str(row["polarity"])

    def mark_rows(self, row_ids: Sequence[str], mark: str, *, records: Sequence[str], why: str, event: str | None = None, by: str = "curator") -> None:
        """A mark on rows (a disposition never deletes a row). ``attributed_elsewhere`` needs the records that show the other cause."""
        findings: list[str] = []
        self._writer(by, findings)
        if mark not in MARKS:
            findings.append(f"a mark is one of {', '.join(MARKS)}")
        if not row_ids:
            findings.append("a mark names the rows it is on")
        for row_id in row_ids:
            if self.row_or_none(row_id) is None:
                findings.append(f"no row `{row_id}`")
        if mark == "attributed_elsewhere" and not records:
            findings.append("`attributed_elsewhere` cites the records that show the other cause")
        for record in records:
            if _ROW_ID.fullmatch(str(record)) and self.row_or_none(record) is None:
                findings.append(f"no row `{record}`")
        if not (isinstance(why, str) and why.strip()):
            findings.append("a mark says why")
        self._raise(findings)
        _append_lines(self._path("ledger", "marks.jsonl"), [{"row": row_id, "mark": mark, "records": list(records), "why": why, "event": event, "round": self.round, "by": by, "at": self._clock()} for row_id in row_ids])
        self._log("mark_rows", by, {"rows": list(row_ids), "mark": mark, "records": list(records), "why": why, "event": event})

    def ingested(self) -> dict[str, dict[str, Any]]:
        return _read_json(self._path("ledger", "ingested.json"), {})

    def mark_ingested(self, run: str, info: Mapping[str, Any], *, by: str = "host") -> None:
        findings: list[str] = []
        self._writer(by, findings, host_only=True)
        self._raise(findings)
        told = self.ingested()
        told[run] = {**dict(info), "round": self.round, "at": self._clock()}
        _write_json(self._path("ledger", "ingested.json"), told)
        self._log("mark_ingested", by, {"run": run, **{k: v for k, v in info.items() if k in ("task", "rows", "program_role", "valid")}})

    # ------------------------------------------------------------------------------- controls on file
    def controls(self) -> dict[str, dict[str, Any]]:
        """``<bundle>|<start>`` -> the valid control run on file: an original, or a program with an entry disabled."""
        return _read_json(self._path("ledger", "controls.json"), {})

    def control_on_file(self, bundle: str, start: str) -> dict[str, Any] | None:
        """The valid control run of ``bundle`` (the digest of the whole linked bundle: program, entries, library code; in a
        campaign with ``@`` and the evaluator and environment it was read under, ``allocation.under_digest``) from
        ``start``, or None. A control on file is used again, never run again."""
        found = self.controls().get(f"{bundle}|{start}")
        return None if found is None else dict(found)

    def keep_control(self, bundle: str, start: str, info: Mapping[str, Any], *, by: str = "host") -> dict[str, Any]:
        """Keep a valid control run (``info``: run, verdict, what). The first one kept for a bundle and start stays."""
        findings: list[str] = []
        self._writer(by, findings, host_only=True)
        if not (isinstance(bundle, str) and bundle and isinstance(start, str) and start):
            findings.append("a control is kept by its bundle and its start")
        if not info.get("run"):
            findings.append("a control names its run")
        self._raise(findings)
        told = self.controls()
        key = f"{bundle}|{start}"
        if key in told:
            return dict(told[key])
        told[key] = {**dict(info), "bundle": bundle, "start": start, "round": self.round, "at": self._clock()}
        _write_json(self._path("ledger", "controls.json"), told)
        self._log("keep_control", by, {"bundle": bundle[:16], "start": start, "run": info.get("run"), "what": info.get("what")})
        return dict(told[key])

    # ------------------------------------------------------------------------------- experiments
    def experiments(self) -> list[dict[str, Any]]:
        return [_read_json(path) for path in sorted(self._path("experiments").glob("X*.json"))]

    def experiment_episodes(self) -> dict[str, dict[str, Any]]:
        """The episodes of every experiment (:func:`episodes_of`), a run counted at the experiment that named it first."""
        told, named = {}, set()
        for record in self.experiments():
            told[record["id"]] = episodes_of(record, named)
            named |= {run.get("run") for run in record.get("runs") or ()}
        return told

    def experiment(self, xid: str) -> dict[str, Any]:
        told = _read_json(self._path("experiments", f"{xid}.json"))
        if told is None:
            raise KeyError(xid)
        return told

    def register_experiment(self, told: Mapping[str, Any], *, by: str = "curator") -> dict[str, Any]:
        """An experiment, registered with its statement (what would count against) before any episode of it runs.

        ``{kind, entry, version, task, statement, copies, starts: {working, confirmation}, program (reliance), from_version (regression)}``.
        Sweeps, regressions and reliance runs are the Host's (``by="host"``)."""
        findings: list[str] = []
        self._writer(by, findings)
        kind = told.get("kind")
        if kind not in EXPERIMENT_KINDS:
            findings.append(f"an experiment's kind is one of {', '.join(EXPERIMENT_KINDS)}")
        if kind in ("sweep", "regression", "reliance") and by != "host":
            findings.append(f"a {kind} is the Host's")
        entry = self._entry_or_none(str(told.get("entry")))
        if entry is None:
            findings.append(f"no entry `{told.get('entry')}`")
        elif not any(item["version"] == told.get("version") for item in entry["versions"]):
            findings.append(f"`{told.get('entry')}` has no version `{str(told.get('version'))[:12]}`")
        if not (isinstance(told.get("task"), str) and told["task"]):
            findings.append("an experiment names the task its runs are of")
        if not (isinstance(told.get("statement"), str) and told["statement"].strip()):
            findings.append("an experiment states, before its runs, what would count against")
        starts = told.get("starts") or {}
        if not isinstance(starts, Mapping) or not all(isinstance(starts.get(key, []), list) for key in ("working", "confirmation")):
            findings.append("`starts` is {working: [...], confirmation: [...]}")
        if kind == "reliance" and not told.get("program"):
            findings.append("a reliance run names the frozen program it disables the entry in")
        if kind == "regression" and not told.get("from_version"):
            findings.append("a regression names the version it re-runs the rows of (`from_version`)")
        self._raise(findings)
        meta = self._meta()
        xid = self._next_id(meta, "X", 4)
        record = {
            "id": xid, "kind": kind, "entry": told["entry"], "version": told["version"], "task": told["task"], "statement": told["statement"],
            "copies": list(told.get("copies") or ()), "starts": {"working": list(starts.get("working", [])), "confirmation": list(starts.get("confirmation", []))},
            "program": told.get("program"), "from_version": told.get("from_version"), "attempt": int(told.get("attempt", 1)),
            "registered_at": self._clock(), "registered_in": self.round, "by": "host" if by == "host" else "session",
            "runs": [], "results": [], "outcome": None, "costs": {}, "readings": {},
        }
        _write_json(self._path("experiments", f"{xid}.json"), record)
        _write_json(self._path("meta.json"), meta)
        self._log("register_experiment", by, {k: record[k] for k in ("id", "kind", "entry", "version", "task", "statement", "starts", "program", "from_version", "attempt")}, {"id": xid})
        return record

    def record_experiment(
        self, xid: str, *, runs: Sequence[Mapping[str, Any]] = (), results: Sequence[str] = (), outcome: str | None = None, costs: Mapping[str, Any] | None = None,
        readings: Mapping[str, Any] | None = None, by: str = "host",
    ) -> dict[str, Any]:
        """What an experiment's runs gave (Host). ``runs``: ``{run, start, set}`` (``set`` of :data:`RUN_SETS`); ``results``:
        row ids; ``outcome``: of :data:`OUTCOMES` for its kind, written once.

        ``costs``: what THIS write spent (:data:`COSTS_ADDED`, ``episodes_by_phase``); the store adds it to what the record
        holds. The episodes are those of the runs handed with them (a run used again from file says ``reused``) and the
        ``episodes_unscored``: another count is refused, and a write of runs without a count is counted here.
        ``readings`` are the state of the experiment: a key written again takes the later value."""
        findings: list[str] = []
        self._writer(by, findings, host_only=True)
        try:
            record = self.experiment(xid)
        except KeyError:
            self._raise([*findings, f"no experiment `{xid}`"])
        for run in runs:
            if not (isinstance(run, Mapping) and isinstance(run.get("run"), str) and run.get("set") in RUN_SETS):
                findings.append(f"a run of an experiment is {{run, start, set}} with set one of {', '.join(RUN_SETS)}")
        for row_id in results:
            if self.row_or_none(row_id) is None:
                findings.append(f"no row `{row_id}`")
        if outcome is not None:
            if outcome not in OUTCOMES[record["kind"]]:
                findings.append(f"the outcome of a {record['kind']} is one of {', '.join(OUTCOMES[record['kind']])}")
            if record["outcome"] is not None:
                findings.append(f"the experiment already has its outcome `{record['outcome']}`")
        self._raise(findings)
        spent = dict(costs or {})
        if unknown := sorted(set(spent) - {*COSTS_ADDED, COSTS_ADDED_BY_PHASE}):
            findings.append(f"a cost is one of {', '.join([*COSTS_ADDED, COSTS_ADDED_BY_PHASE])}, not {', '.join(unknown)}")
        ran = episode_runs(runs, {run["run"] for run in record["runs"]})
        took = len(ran) + int(spent.get("episodes_unscored") or 0)
        if runs:
            spent.setdefault("episodes", took)
        if spent.get("episodes", took) != took:
            findings.append(f"the write counts {spent['episodes']} episodes and its episode runs are {len(ran)}" + (f", with {took - len(ran)} not scored" if took > len(ran) else ""))
        if COSTS_ADDED_BY_PHASE in spent and sum(spent[COSTS_ADDED_BY_PHASE].values()) != took:
            findings.append(f"the write's episodes by phase are {sum(spent[COSTS_ADDED_BY_PHASE].values())} and it took {took}")
        self._raise(findings)
        self._keep_replaced("experiments", xid, xid, json.loads(json.dumps(record)), record.get("registered_in"))
        record["runs"] = [*record["runs"], *[dict(run) for run in runs]]
        record["results"] = [*record["results"], *results]
        if outcome is not None:
            record["outcome"], record["outcome_in"] = outcome, self.round
        if spent:
            record["costs"] = _add_costs(record["costs"], spent)
        if readings:
            record["readings"] = {**record["readings"], **dict(readings)}
        _write_json(self._path("experiments", f"{xid}.json"), record)
        self._log("record_experiment", by, {"id": xid, "runs": [run.get("run") for run in runs], "results": len(results), "outcome": outcome,
                                            "costs": dict(record["costs"]) if spent else {}})  # as they stand after this write
        return record

    # ------------------------------------------------------------------------------- starts the Host found eligible
    def eligible_starts(self, task: str) -> list[str]:
        return list(_read_json(self._path("starts", f"{slug(task)}.json"), {"starts": []})["starts"])

    def put_eligible_starts(self, task: str, starts: Sequence[str], *, by: str = "host") -> None:
        findings: list[str] = []
        self._writer(by, findings, host_only=True)
        if not all(isinstance(start, str) and start for start in starts):
            findings.append("a start is named by a text")
        self._raise(findings)
        before = _read_json(self._path("starts", f"{slug(task)}.json"))
        if before is not None:
            self._keep_replaced("starts", slug(task), task, before, None)
        _write_json(self._path("starts", f"{slug(task)}.json"), {"task": task, "starts": list(starts), "at": self._clock()})
        self._log("put_eligible_starts", by, {"task": task, "starts": list(starts)})

    # ------------------------------------------------------------------------------- events
    def events(self) -> list[dict[str, Any]]:
        """Every event and disposition of every round, in the order written."""
        found: list[dict[str, Any]] = []
        for path in self._path("events").glob("*.jsonl"):
            found += _read_lines(path)
        return sorted(found, key=lambda item: item["seq"])

    def append_event(self, event: Mapping[str, Any], *, by: str = "host") -> dict[str, Any]:
        """An event (Host only): ``{kind, entry?, version?, item?, rows?, blocking, ...}``; it gets an id and a sequence number."""
        findings: list[str] = []
        self._writer(by, findings, host_only=True)
        if not (isinstance(event.get("kind"), str) and event["kind"]):
            findings.append("an event has a kind")
        if type(event.get("blocking", False)) is not bool:
            findings.append("`blocking` is true or false")
        self._raise(findings)
        meta = self._meta()
        number = int(meta["next"].get("V", 1))
        meta["next"]["V"] = number + 1
        record = {**dict(event), "id": f"V{number:05d}", "seq": number, "round": self.round, "at": self._clock(), "blocking": bool(event.get("blocking", False))}
        _append_lines(self._path("events", f"{slug(self.round) if self.round != ROUND_HOST else ROUND_HOST}.jsonl"), [record])
        _write_json(self._path("meta.json"), meta)
        self._log("append_event", by, {"id": record["id"], "kind": record["kind"], "entry": record.get("entry"), "blocking": record["blocking"]})
        return record

    # ------------------------------------------------------------------------------- releases
    def releases(self) -> list[dict[str, Any]]:
        found = [_read_json(path) for path in self._path("releases").glob("L*.json")]
        return sorted(found, key=lambda item: item["n"])

    def write_release(self, n: int, offered: Sequence[Mapping[str, Any]], *, task: str | None, changes: Sequence[Mapping[str, Any]] = (), by: str = "host", **more: Any) -> dict[str, Any]:
        """``releases/L<n>.json``: the (entry, version, state, label) set offered to the next Actor, each with its card and
        the digest of the card (``visible``), and what an Actor sees differ from the release before (``changes``).
        Written once: an earlier release is never written again. The file holds no time: the same content is the same bytes.
        ``more``: fields added after 1.0 (``form``, ``summary``, and ``not_offered``: each entry that was to be offered and
        could not be, with why)."""
        findings: list[str] = []
        self._writer(by, findings, host_only=True)
        if type(n) is not int or n < 0:
            findings.append("a release is numbered from 0")
        elif self._path("releases", f"L{n}.json").exists():
            findings.append(f"release L{n} is written already")
        for item in offered:
            if self._entry_or_none(str(item.get("entry"))) is None:
                findings.append(f"no entry `{item.get('entry')}`")
        self._raise(findings)
        # No clock in the file: its bytes are a function of its content, so a release cut again from the same store is
        # the same file (its digest names the library); when it was cut is in the round's log.
        record = {"n": n, "label": f"L{n}", "task": task, "offered": [dict(item) for item in offered], "changes": [dict(item) for item in changes], "round": self.round, **more}
        _write_json(self._path("releases", f"L{n}.json"), record)
        self._log("write_release", by, {"n": n, "task": task, "offered": len(record["offered"])})
        return record

    # ------------------------------------------------------------------------------- the log of a round
    def round_log(self, name: str) -> list[dict[str, Any]]:
        return _read_lines(self._path("rounds", f"{slug(name) if name != ROUND_HOST else ROUND_HOST}.jsonl"))

    # ------------------------------------------------------------------------------- search
    def search(self, text: str) -> list[dict[str, Any]]:
        """Entries (rejected and withdrawn included) and hypotheses whose words hold ``text`` (case ignored), in the order
        they were made. Units are listed by task (``units``), not searched: the store names no pair by itself."""
        needle = str(text or "").strip().lower()
        if not needle:
            return []
        found: list[dict[str, Any]] = []
        for entry in self.entries():
            fields = {"name": entry["name"], **{f"contract.{k}": v for k, v in entry["contract"].items() if isinstance(v, str)}}
            fields.update({f"scope.{item['id']}": item["text"] for item in entry["scope"]})
            hits = sorted(key for key, value in fields.items() if needle in str(value).lower())
            if hits:
                state = entry.get("state") or {}
                found.append({"kind": "entry", "id": entry["id"], "name": entry["name"], "entry_kind": entry["kind"], "state": state.get("state"), "withdrawn": bool(entry.get("withdrawn")), "matched_in": hits})
        for told in self.hypotheses():
            fields = {key: told.get(key) for key in ("title", "entry_sketch", "refuted_by")}
            fields.update({f"history.{n}": item.get("why") for n, item in enumerate(told.get("history") or ())})
            hits = sorted(key for key, value in fields.items() if isinstance(value, str) and needle in value.lower())
            if hits:
                found.append({"kind": "hypothesis", "id": told["id"], "title": told["title"], "status": told["status"], "matched_in": hits})
        return found
