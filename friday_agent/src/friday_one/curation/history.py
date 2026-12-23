"""The knowledge base of a campaign as it stood after any task, from its records alone: no run, no session, no model.

The store appends: a scope sentence is withdrawn, never erased; a version is superseded, never replaced; a contract keeps
every form it had; rows, marks, events and the rounds' logs are lines. Each of these names the round it was written in
(a round is a task) and most of them the time. A state of the past is therefore a *cut*: with ``o(r)`` the place of a
round in the campaign's order and ``t(x)`` the time of a record ``x`` written in round ``r(x)``, the store as release
``L`` was written, in round ``R`` at time ``T``, is ::

    cut(L) = { x : o(r(x)) < o(R),  or  o(r(x)) = o(R) and (t(x) unknown or t(x) <= T) }

with every status that a later record changed read back (a version superseded by a version published after the cut
stands as published; an entry withdrawn after it is not withdrawn).

:func:`cut` writes that store to a new directory, where every reader of a store reads it (``Store(directory)``).
:func:`verify` shows that the cut is right: from the entries, the ledger and the code store it makes each release again
and compares the bytes with the release that was cut then, file and package. A release's own file is a second,
independent record of the same state; where the two differ, the difference is told, not repaired.

:func:`knowledge_base` tells one state, :func:`timeline` every entry over all releases (learning curves read it),
:func:`changes` what happened to given entries between two releases (the provenance of a final program reads it).

Everything here reads: files are opened for reading, no lock is taken, nothing is written below the directory read.
What a record does not say is listed under ``gaps``; nothing is guessed.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import tempfile
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one.curation import store as st

HOST = st.ROUND_HOST


class Records:
    """The files of one store, read once, and the order of its rounds."""

    def __init__(self, store_dir: Path | str) -> None:
        self.dir = Path(store_dir)
        if not (self.dir / "meta.json").is_file():
            raise FileNotFoundError(f"{self.dir} holds no store (no meta.json)")
        self.meta = st._read_json(self.dir / "meta.json")
        self.tasks: list[str] = list(self.meta["tasks"])
        self.releases = sorted((st._read_json(path) for path in (self.dir / "releases").glob("L*.json")), key=lambda item: int(item["n"]))
        self.entries = {path.stem: st._read_json(path) for path in sorted((self.dir / "entries").glob("E*.json"))}
        self.logs = {path.stem: st._read_lines(path) for path in sorted((self.dir / "rounds").glob("*.jsonl"))}
        self.lines = sorted((line for lines in self.logs.values() for line in lines), key=lambda line: str(line.get("at")))

    def order(self, name: Any) -> int | None:
        return self.tasks.index(name) if name in self.tasks else None

    def written_at(self, n: int) -> str | None:
        """When release ``n`` was written: the round's log, or the file itself (the form before it lost its clock)."""
        for line in self.lines:
            if line.get("op") == "write_release" and (line.get("args") or {}).get("n") == n:
                return str(line["at"])
        return next((item.get("at") for item in self.releases if int(item["n"]) == n), None)

    def release(self, n: int) -> dict[str, Any]:
        found = next((item for item in self.releases if int(item["n"]) == int(n)), None)
        if found is None:
            raise KeyError(f"no release L{n}; the store has {', '.join(str(item['label']) for item in self.releases) or 'none'}")
        return found


class Cut:
    """What stood at one point: a round, and within it a time (None: its end)."""

    def __init__(self, records: Records, *, release: int | None = None, task: str | None = None, before_release: bool = False) -> None:
        if (release is None) == (task is None):
            raise ValueError("name one point: a release or a task")
        self.records, self.release, self.time, self.before_release = records, None, None, before_release
        if release is not None:
            told = records.release(release)
            self.release, self.round, self.time = int(told["n"]), told.get("round") or told.get("task"), records.written_at(int(release))
        else:
            self.round = task
        place = records.order(self.round)
        if place is None and self.round == HOST:
            place = -1  # the library the campaign began with (friday_one.curation.carried): before every task
        if place is None:
            raise KeyError(f"the store knows no task `{self.round}`; it has {', '.join(records.tasks) or 'none'}")
        self.place: int = place
        if release is None:
            before = [int(item["n"]) for item in records.releases if (records.order(item.get("round") or item.get("task")) or 0) <= place]
            self.release = max(before, default=None)

    def stood(self, round: Any, at: Any = None) -> bool:
        """Whether something written in ``round`` at ``at`` was there (a round that is not known: by its time; neither: taken as there)."""
        if round is None:
            return at is None or self.time is None or str(at) <= self.time
        place = self.records.order(round)
        if place is None:  # written by the Host outside any round: its time decides
            return at is None or (str(at) <= self.time if self.time is not None else self._before_the_next_round(at))
        if place != self.place:
            return place < self.place
        return self.time is None or at is None or str(at) <= self.time

    def _before_the_next_round(self, at: Any) -> bool:
        after = [str(line["at"]) for line in self.records.lines if line.get("op") == "begin_round" and (self.records.order((line.get("args") or {}).get("round")) or 0) > self.place]
        return not after or str(at) < min(after)

    def line(self, line: Mapping[str, Any]) -> bool:
        return self.stood(line.get("round"), line.get("at"))


# ------------------------------------------------------------------------------------------------ one entry
def _entry(entry: Mapping[str, Any], point: Cut, gaps: list[str]) -> dict[str, Any] | None:
    if not point.stood(entry.get("created_in"), entry.get("created_at")):
        return None
    told = copy.deepcopy(dict(entry))
    eid = told["id"]
    published = {item["version"]: item.get("published_at") for item in told["versions"]}
    versions = []
    for item in told["versions"]:
        if not point.stood(item.get("added_in"), item.get("added_at")):
            continue
        if item.get("superseded_by") is not None and not point.stood(published.get(item["superseded_by"])):
            item.update(status="published", superseded_by=None)
        if item.get("rejected_in") is not None and not point.stood(item["rejected_in"]):
            item.update(status=_status_added(point.records, eid, item["version"]))
            for key in ("rejected_in", "rejected_why"):
                item.pop(key, None)
        if item.get("published_at") is not None and not point.stood(item["published_at"]):
            item.update(status=_status_added(point.records, eid, item["version"]), published_at=None, published_by=None)
        versions.append(item)
    told["versions"] = versions
    scope = []
    for item in told.get("scope") or ():
        if not point.stood(item.get("added_in"), item.get("added_at")):
            continue
        if item.get("withdrawn_in") and not point.stood(item["withdrawn_in"], item.get("withdrawn_at")):
            item["withdrawn_in"] = None
            for key in ("withdrawn_at", "withdrawn_why"):
                item.pop(key, None)
        scope.append(item)
    told["scope"] = scope
    told["contract"], history = _contract(entry, point, gaps)
    if "contract_history" in entry:
        told["contract_history"] = history
    told["copies"] = [item for item in told.get("copies") or () if point.stood(item.get("round"))]
    told["state_history"] = [item for item in told.get("state_history") or () if point.stood(item.get("round"), item.get("at"))]
    if len(told["state_history"]) != len(entry.get("state_history") or ()) or not point.stood((entry.get("state") or {}).get("computed_in")):
        last = told["state_history"][-1] if told["state_history"] else None
        told["state"] = None if last is None else {key: last.get(key) for key in ("state", "substate", "reason", "route", "version")}
    if told.get("withdrawn") and not point.stood(told["withdrawn"].get("round")):
        told["withdrawn"] = None
    return told


def _status_added(records: Records, eid: str, version: str) -> str:
    """The status a version was added with (``draft`` or ``observed``), from the round's log."""
    for line in records.lines:
        args = line.get("args") or {}
        if line.get("op") == "add_version" and args.get("id") == eid and args.get("version") == version:
            return str(args.get("status") or "draft")
    return "draft"


def _contract(entry: Mapping[str, Any], point: Cut, gaps: list[str]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The contract as it stood, and its history to there. An entry written before the history was kept is read from the
    rounds' logs, which hold every change that was short enough to be kept there."""
    history = list(entry.get("contract_history") or ())
    if history:
        stood = [dict(item) for item in history if point.stood(item.get("set_in"), item.get("set_at"))]
        return (dict(stood[-1]["contract"]) if stood else {}), stood
    changes = [line for line in point.records.lines if line.get("op") == "set_contract" and ((line.get("args") or {}).get("id") == entry["id"] or "omitted_chars" in (line.get("args") or {}))]
    if all(point.line(line) for line in changes):
        return dict(entry.get("contract") or {}), []
    contract: dict[str, Any] = {}
    for line in changes:
        if not point.line(line):
            break
        if "omitted_chars" in line["args"]:
            gaps.append(f"{entry['id']}: a contract set in {line.get('round')} was too long for the round's log, and the store kept no history then")
            continue
        contract.update(line["args"].get("contract") or {})
    return contract, []


# ------------------------------------------------------------------------------------------------ the whole store
def cut(store_dir: Path | str, into: Path | str, *, release: int | None = None, task: str | None = None, before_release: bool = False, records: Records | None = None) -> dict[str, Any]:
    """Write the store as it stood when ``release`` was written, or at the end of ``task``'s round, to ``into`` (which must
    not exist). ``before_release``: without that release itself (the state it was made from). Returns
    ``{at, gaps, undated}``."""
    records = records or Records(store_dir)
    point = Cut(records, release=release, task=task, before_release=before_release)
    into, source = Path(into), records.dir
    into.mkdir(parents=True, exist_ok=False)
    gaps: list[str] = []
    entries = [told for told in (_entry(entry, point, gaps) for entry in records.entries.values()) if told is not None]
    for told in entries:
        st._write_json(into / "entries" / f"{told['id']}.json", told)
        for item in told["versions"]:
            path = Path("ledger") / told["id"] / f"{item['version']}.jsonl"
            rows = [row for row in st._read_lines(source / path) if point.line(row)]
            if rows:
                st._append_lines(into / path, rows)
            code = Path("code") / "versions" / f"{item['version']}.json"
            if (source / code).is_file():
                (into / code).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / code, into / code)
        for item in told["copies"]:
            where = Path("code") / "copies" / str(item["id"])
            if (source / where).is_dir() and not (into / where).exists():
                shutil.copytree(source / where, into / where)
    marks = [mark for mark in st._read_lines(source / "ledger" / "marks.jsonl") if point.line(mark)]
    if marks:
        st._append_lines(into / "ledger" / "marks.jsonl", marks)
    for folder in ("events", "rounds"):
        for path in sorted((source / folder).glob("*.jsonl")):
            lines = [line for line in st._read_lines(path) if point.line(line)]
            if folder == "rounds" and before_release:
                lines = [line for line in lines if not (line.get("op") == "write_release" and (line.get("args") or {}).get("n") == point.release)]
            if lines:
                st._append_lines(into / folder / path.name, lines)
    for path in sorted((source / "earlier").glob("*/*.jsonl")):
        lines = [line for line in st._read_lines(path) if point.stood(line.get("replaced_in"), line.get("replaced_at"))]
        if lines:
            st._append_lines(into / "earlier" / path.parent.name / path.name, lines)
    for name in ("ingested", "controls"):
        kept = st._read_json(source / "ledger" / f"{name}.json")
        if kept is not None:
            st._write_json(into / "ledger" / f"{name}.json", {key: value for key, value in kept.items() if point.line(value)})
    _counters(into, entries)
    _experiments(records, point, into, gaps)
    _hypotheses(records, point, into, gaps)
    _units(records, point, into, gaps)
    _starts(records, point, into)
    for item in records.releases:
        if point.release is not None and (int(item["n"]) < point.release or int(item["n"]) == point.release and not before_release):
            (into / "releases").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / "releases" / f"{item['label']}.json", into / "releases" / f"{item['label']}.json")
    _meta(records, point, into, entries)
    undated = _stage(records, point, into)
    return {"at": {"release": None if point.release is None else f"L{point.release}", "round": point.round, "place": point.place + 1, "time": point.time}, "gaps": gaps, "undated": undated}


def _stage(records: Records, point: Cut, into: Path) -> list[str]:
    """The curate stage's own files beside the store's (each task's final program, its gate's originals, its log), those of
    the tasks up to the point. They carry no round: what a later round added to an earlier task's is in them (told)."""
    names = {st.slug(task): task for task in records.tasks}
    undated = []
    for folder in ("curation", "gate"):
        for path in sorted((records.dir / folder).glob("*")):
            task = next((names[slug] for slug in names if path.stem in (slug, f"allowance-{slug}", f"planning-{slug}")), None)
            if not path.is_file() or task is not None and not point.stood(task):
                continue
            (into / folder).mkdir(parents=True, exist_ok=True)
            if path.suffix == ".jsonl" and task is None:  # one file over all rounds, a line each says its own (the candidates of each round)
                text = [line for line in st._whole_lines(path) if line.strip() and point.stood(json.loads(line).get("round"))]
                (into / folder / path.name).write_text("".join(text), encoding="utf-8")
                continue
            told = st._read_json(path) if path.suffix == ".json" and task is None else None
            if isinstance(told, dict):
                st._write_json(into / folder / path.name, {key: value for key, value in told.items() if (whose := _task_of(records, key, value)) is None or point.stood(whose)})
                undated.append(f"{folder}/{path.name}")
            elif isinstance(told, list):  # the rounds, a row each
                st._write_json(into / folder / path.name, [row for row in told if not isinstance(row, dict) or point.stood(row.get("round"))])
            else:
                shutil.copyfile(path, into / folder / path.name)
    return undated


def _task_of(records: Records, key: str, value: Any) -> str | None:
    """The task a line of the stage's keyed files is about: named by its key, or by its own ``task`` (the starts); None: none is named."""
    return next((task for task in (key.split("|")[0], value.get("task") if isinstance(value, Mapping) else None) if task is not None and records.order(task) is not None), None)


def _counters(into: Path, entries: Iterable[Mapping[str, Any]]) -> None:
    counters: dict[str, dict[str, Any]] = {}
    for entry in entries:
        for item in entry["versions"]:
            for row in st._read_lines(into / "ledger" / entry["id"] / f"{item['version']}.jsonl"):
                key = "|".join([entry["id"], item["version"], row["claim"], row["task"], row["grade"], st.role_class(row["program_role"])])
                told = counters.setdefault(key, {"n+": 0, "n-": 0, "n0": 0, "starts": []})
                told[f"n{row['polarity']}"] += 1
                if row.get("start") is not None and row["start"] not in told["starts"]:
                    told["starts"].append(row["start"])
    st._write_json(into / "ledger" / "counters.json", counters)


def _replaced(records: Records, point: Cut, kind: str, name: str) -> dict[str, Any]:
    """The forms that stood at the point, of the records a later round changed: of each, what the first change after the
    point replaced (``Store._keep_replaced``)."""
    found: dict[str, Any] = {}
    for line in st._read_lines(records.dir / "earlier" / kind / f"{name}.jsonl"):
        if not point.stood(line.get("replaced_in"), line.get("replaced_at")):
            found.setdefault(line["key"], line["record"])
    return found


def _experiments(records: Records, point: Cut, into: Path, gaps: list[str]) -> None:
    for path in sorted((records.dir / "experiments").glob("X*.json")):
        told = st._read_json(path)
        if not point.stood(told.get("registered_in"), told.get("registered_at")):
            continue
        said = [line for line in records.lines if line.get("op") == "record_experiment" and (line.get("args") or {}).get("id") == told["id"]]
        earlier = [line for line in said if point.line(line)]
        kept = _replaced(records, point, "experiments", told["id"])
        if told["id"] in kept:
            told = kept[told["id"]]
        elif len(earlier) != len(said):
            named = [run for line in earlier for run in line["args"].get("runs") or ()]
            told["runs"] = [run for run in told["runs"] if run.get("run") in named]
            told["results"] = told["results"][:sum(int(line["args"].get("results") or 0) for line in earlier)]
            if not any(line["args"].get("outcome") for line in earlier):
                told["outcome"] = None
                told.pop("outcome_in", None)
            # a line's costs are the record's as they stood after that write (in 1.0 a write replaced a cost: the same reading)
            told["costs"] = {key: value for line in earlier for key, value in (line["args"].get("costs") or {}).items()}
            if told.get("readings"):
                gaps.append(f"{told['id']}: its readings were written again later; the store keeps their last form only")
                told["readings"] = {}
        st._write_json(into / "experiments" / path.name, told)


def _hypotheses(records: Records, point: Cut, into: Path, gaps: list[str]) -> None:
    for path in sorted((records.dir / "hypotheses").glob("H*.json")):
        told = st._read_json(path)
        if not point.stood(told.get("stated_in"), told.get("stated_at")):
            continue
        kept = _replaced(records, point, "hypotheses", told["id"])
        later = [item for item in told.get("history") or () if not point.stood(item.get("round"))]
        if told["id"] in kept:
            told = kept[told["id"]]
        elif later:
            told = {**told, "history": [item for item in told["history"] if item not in later], "status": "open", "realised_as": None}
            gaps.append(f"{told['id']}: changed later ({', '.join(sorted({str(what) for item in later for what in item.get('what') or ()}))}), and its earlier form was not kept")
        st._write_json(into / "hypotheses" / path.name, told)


def _units(records: Records, point: Cut, into: Path, gaps: list[str]) -> None:
    said = [line for line in records.lines if line.get("op") == "dispose" and point.line(line)]
    for path in [*sorted((records.dir / "units").glob("*.json")), *sorted((records.dir / "claims").glob("*.json"))]:  # claims: ``curator.planning_view``
        told = st._read_json(path)
        if not point.stood(told.get("task"), told.get("at")):
            continue
        kept = _replaced(records, point, path.parent.name, path.stem)
        for unit in told["units"]:
            disposition = unit.get("disposition")
            if not disposition or point.stood(disposition.get("round"), disposition.get("at")):
                continue
            if unit["ref"] in kept:
                unit["disposition"] = kept[unit["ref"]]
                continue
            before = [line for line in said if (line.get("args") or {}).get("unit") == unit["ref"]]
            unit["disposition"] = None if not before else {**{key: before[-1]["args"].get(key) for key in ("what", "ref", "ground", "why", "records")},
                                                           "round": before[-1]["round"], "by": before[-1]["by"], "at": before[-1]["at"]}
            if any("omitted_chars" in (line.get("args") or {}) for line in said):
                gaps.append(f"{unit['ref']}: an earlier disposition may have been too long for the round's log")
        st._write_json(into / path.parent.name / path.name, told)


def _starts(records: Records, point: Cut, into: Path) -> None:
    for path in sorted((records.dir / "starts").glob("*.json")):
        told = st._read_json(path)
        said = [line for line in records.lines if line.get("op") == "put_eligible_starts" and (line.get("args") or {}).get("task") == told.get("task")]
        stood = [line for line in said if point.line(line)]
        kept = _replaced(records, point, "starts", path.stem)
        if told.get("task") in kept:
            told = kept[told["task"]]
        elif len(stood) != len(said):
            if not stood:
                continue
            told = {**told, "starts": list(stood[-1]["args"]["starts"]), "at": stood[-1]["at"]}
        st._write_json(into / "starts" / path.name, told)


def _meta(records: Records, point: Cut, into: Path, entries: Sequence[Mapping[str, Any]]) -> None:
    def following(ids: Iterable[str]) -> int:
        return 1 + max((int(re.sub(r"\D", "", one)) for one in ids), default=0)

    added = {str((line.get("args") or {}).get("task")) for line in records.lines if line.get("op") == "add_task" and point.line(line)}
    tasks = [task for index, task in enumerate(records.tasks) if (task in added if added else index <= point.place)]
    counted = {"E": following(entry["id"] for entry in entries), "H": following(path.stem for path in (into / "hypotheses").glob("H*.json")),
               "X": following(path.stem for path in (into / "experiments").glob("X*.json")),
               "V": following(event["id"] for path in (into / "events").glob("*.jsonl") for event in st._read_lines(path))}
    after = records.meta.get("after") or {}  # a campaign that began with another's library: its ids go on after that one's
    counted = {key: max(value, int(after.get(key, 1))) for key, value in counted.items()}
    st._write_json(into / "meta.json", {"tasks": tasks, "next": {key: value for key, value in counted.items() if value > 1}, **({"after": after} if after else {})})


# ================================================================================================ telling
def knowledge_base(store_dir: Path | str, *, release: int | None = None, task: str | None = None) -> dict[str, Any]:
    """The knowledge base at one point: every entry with its versions, state, scope, contract, evidence and dependencies.

    ``state`` and ``label`` are the release's where the entry was offered in it, else the last state the Host wrote."""
    with tempfile.TemporaryDirectory(prefix="history-") as scratch:
        told = cut(store_dir, Path(scratch) / "store", release=release, task=task)
        store = st.Store(Path(scratch) / "store")
        releases = store.releases()
        offered = {item["entry"]: item for item in (releases[-1]["offered"] if releases else ())}
        entries, marks = store.entries(), store.marks()
        needed_by: dict[str, list[str]] = {}
        for entry in entries:
            for other in dict.fromkeys(other for item in entry["versions"] for other in item.get("depends_on") or ()):
                needed_by.setdefault(other, []).append(entry["id"])
        listed = []
        for entry in entries:
            rows = store.rows(entry["id"])
            now = offered.get(entry["id"])
            current = store.current_version(entry["id"])
            count: dict[str, dict[str, int]] = {}
            for row in rows:
                by = count.setdefault(row["version"], {"rows": 0, "+": 0, "-": 0, "0": 0})
                by["rows"] += 1
                by[store.effective_polarity(row, marks)] += 1
            listed.append({
                "id": entry["id"], "name": entry["name"], "kind": entry["kind"], "source_tasks": entry["source_tasks"], "offered": now is not None,
                "state": (now or entry.get("state") or {}).get("state"), "label": (now or {}).get("label"), "withdrawn": entry.get("withdrawn"),
                "version": (now or current or {}).get("version"),
                "versions": [{**{key: item.get(key) for key in ("version", "ordinal", "status", "inherits", "added_in", "published_at", "superseded_by", "depends_on")},
                              "evidence": count.get(item["version"])} for item in entry["versions"]],
                "scope": [{key: item.get(key) for key in ("id", "text", "type", "added_in")} for item in store.scope(entry["id"], version=(now or current or {}).get("version"))],
                "contract": entry["contract"], "tasks_with_rows": sorted({row["task"] for row in rows}, key=store.task_index),
                "depends_on": list((current or {}).get("depends_on") or ()), "dependents": needed_by.get(entry["id"], []),
            })
        return {**told, "tasks": store.tasks(), "releases": [item["label"] for item in releases], "entries": listed}


def _cards(release: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(item["entry"]): dict(item["card"]) for item in release.get("offered") or () if isinstance(item.get("card"), Mapping)}


def _fields(was: Mapping[str, Any], now: Mapping[str, Any]) -> list[str]:
    return sorted(key for key in set(was) | set(now) if was.get(key) != now.get(key))


def timeline(store_dir: Path | str) -> list[dict[str, Any]]:
    """One row per entry and release it stood in (or left at): what an Actor could read of it then, and what had changed."""
    before: dict[str, dict[str, Any]] = {}
    rows = []
    for item in Records(store_dir).releases:
        now = _cards(item)
        for eid in [*now, *(one for one in before if one not in now)]:
            card, was = now.get(eid), before.get(eid)
            rows.append({"release": item["label"], "round": item.get("round") or item.get("task"), "entry": eid, "name": (card or was or {}).get("name"), "offered": card is not None,
                         "state": None if card is None else card.get("state"), "version": None if card is None else card.get("version"),
                         "scope": None if card is None else len(card.get("scope") or ()), "lines": None if card is None else card.get("lines"),
                         "changed": ["offered"] if was is None else ["no_longer_offered"] if card is None else _fields(was, card)})
        before = now
    return rows


def changes(store_dir: Path | str, entries: Iterable[str], *, after: int, until: int) -> list[dict[str, Any]]:
    """What an Actor would have seen change of ``entries``, release by release, after L``after`` up to L``until``: read from
    the release files, so of any form of them. ``why``: the reason on record for a withdrawal of the entry."""
    records, wanted = Records(store_dir), {str(eid) for eid in entries}
    by_number = {int(item["n"]): item for item in records.releases}
    before = _cards(by_number[after]) if after in by_number else {}
    told = []
    for n in sorted(number for number in by_number if after < number <= until):
        now = _cards(by_number[n])
        for eid in sorted(wanted):
            was, card = before.get(eid), now.get(eid)
            if was == card:
                continue
            row: dict[str, Any] = {"release": f"L{n}", "round": by_number[n].get("round") or by_number[n].get("task"), "entry": eid, "name": (card or was or {}).get("name"),
                                   "change": "offered" if was is None else "no_longer_offered" if card is None else "card",
                                   "fields": [] if was is None or card is None else _fields(was, card), "version": {"before": (was or {}).get("version"), "after": (card or {}).get("version")}}
            withdrawn = (records.entries.get(eid) or {}).get("withdrawn")
            if card is None and withdrawn:
                row["why"] = withdrawn.get("why")
            told.append(row)
        before = now
    return told


# ================================================================================================ checking
def verify(store_dir: Path | str, library_root: Path | str) -> dict[str, Any]:
    """Make every release again from the entries, the ledger and the code store as they stood, and compare the bytes.

    ``file``: ``equal`` when the release file is the same bytes; ``equal_in_its_fields`` when the record is of an earlier
    form (no ``changes``, a clock) and every field it holds is the same; else ``differs`` with what. ``package``: the
    released package, file by file. State and label are taken as recorded (they are a judgement by the rule of that time);
    everything else of a card is made anew."""
    from friday_agent import library as library_code
    from friday_one.curation import lift, view

    records, root = Records(store_dir), Path(library_root)
    rows: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="history-") as scratch:
        workshop = lift._workshop(Path(scratch) / "lift", (), "")
        for item in records.releases:
            n = int(item["n"])
            row: dict[str, Any] = {"release": item["label"], "round": item.get("round")}
            rows.append(row)
            where = Path(scratch) / f"L{n}"
            row["gaps"] = cut(store_dir, where / "store", release=n, before_release=True, records=records)["gaps"]
            store = st.Store(where / "store", round=item.get("round") or None)
            offered = [{key: one[key] for key in ("entry", "name", "version", "state", "label")} for one in item["offered"]]
            try:
                again = view.release(store, n, code=lift.CodeStore(where / "store" / "code"), workshop=workshop, root=where / "library", task=item.get("task"), offered=offered,
                                     form=int(item.get("form") or 1), summary=bool(item.get("summary")))
            except (ValueError, KeyError, OSError) as refused:
                row.update(file="not_made", package="not_made", why=f"{type(refused).__name__}: {refused}")
                continue
            made = where / "store" / "releases" / f"L{n}.json"
            differ = _differ({key: value for key, value in item.items() if key != "at"}, st._read_json(made))
            same = made.read_bytes() == (records.dir / "releases" / f"L{n}.json").read_bytes()
            row["file"] = "equal" if same else "differs" if differ else "equal_in_its_fields"
            if differ:
                row["differ"] = differ[:40]
            if again.get("not_offered"):
                row["not_offered_again"] = [{"name": one["name"], "why": one["why"]} for one in again["not_offered"]]
            package, mine = _package_of(root, item), Path(again["path"])
            if package is None:
                row["package"] = "not_on_file"
                continue
            names = sorted({path.name for folder in (package, mine) for path in folder.iterdir() if path.is_file()})
            other = [name for name in names if not (package / name).is_file() or not (mine / name).is_file() or (package / name).read_bytes() != (mine / name).read_bytes()]
            row.update(package="equal" if not other else "differs", package_files=names, snapshot_sha256=library_code.snapshot_sha256(package))
            if other:
                row["package_differs_in"] = other
    return {"store": str(store_dir), "releases": rows,
            "summary": {"releases": len(rows), "files_equal": sum(row.get("file") == "equal" for row in rows), "files_equal_in_their_fields": sum(row.get("file") == "equal_in_its_fields" for row in rows),
                        "packages_equal": sum(row.get("package") == "equal" for row in rows), "gaps": sum(len(row["gaps"]) for row in rows),
                        "whole": all(row.get("file") in ("equal", "equal_in_its_fields") and row.get("package") == "equal" for row in rows)}}


def _differ(recorded: Any, made: Any, at: str = "") -> list[str]:
    """Where a recorded value and the one made again differ, in what the record holds (a field it has not is no difference)."""
    if isinstance(recorded, Mapping) and isinstance(made, Mapping):
        return [text for key, value in recorded.items() for text in (_differ(value, made[key], f"{at}.{key}") if key in made else [f"{at}.{key}: not made again"])]
    if isinstance(recorded, list) and isinstance(made, list):
        if len(recorded) != len(made):
            return [f"{at}: {len(recorded)} on record, {len(made)} made again"]
        return [text for index, (one, other) in enumerate(zip(recorded, made, strict=True)) for text in _differ(one, other, f"{at}[{index}]")]
    return [] if recorded == made else [f"{at}: {str(recorded)[:80]!r} on record, {str(made)[:80]!r} made again"]


def _package_of(root: Path, release: Mapping[str, Any]) -> Path | None:
    """The package a release names: its own, or its parent's when it was byte for byte the parent's (``view.LibraryView.of``)."""
    from friday_agent import library as library_code

    numbered = [int(path.name[1:]) for path in root.glob("L*") if path.name[1:].isdigit() and (path / library_code.PACKAGE_DIR).is_dir()]
    below = max((number for number in numbered if number <= int(release["n"])), default=None)
    return None if below is None else root / f"L{below}" / library_code.PACKAGE_DIR


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m friday_one.curation.history", description="A store's knowledge base as it stood after any task (reads only).")
    parser.add_argument("store", type=Path, help="the store directory (<campaign>/store)")
    parser.add_argument("--at", help="a release (L3) or a task: tell the knowledge base there")
    parser.add_argument("--into", type=Path, help="with --at: write the store as it stood to this new directory")
    parser.add_argument("--timeline", action="store_true", help="one row per entry and release")
    parser.add_argument("--verify", type=Path, metavar="LIBRARY", help="make every release again and compare it with the packages below this directory")
    args = parser.parse_args(argv)
    if args.verify is not None:
        told: Any = verify(args.store, args.verify)
    elif args.timeline:
        told = timeline(args.store)
    elif args.at:
        point: dict[str, Any] = {"release": int(args.at[1:])} if re.fullmatch(r"L\d+", args.at) else {"task": args.at}
        told = cut(args.store, args.into, **point) if args.into is not None else knowledge_base(args.store, **point)
    else:
        parser.error("say what to tell: --at, --timeline or --verify")
    print(json.dumps(told, indent=1, ensure_ascii=False))
    return 0 if args.verify is None or told["summary"]["whole"] else 1


__all__: Sequence[str] = ("Cut", "Records", "changes", "cut", "knowledge_base", "timeline", "verify")


if __name__ == "__main__":
    raise SystemExit(main())
