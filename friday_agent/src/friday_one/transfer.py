"""Backward transfer by *version adoption*: a copy of an accepted task's program that takes a published library entry can
become that task's official program, when the campaign's own training records show that nothing the task had is lost.

Two things carry one name, so the words are fixed here. In the Curator's store an experiment of kind ``adoption`` is a gate of an
entry in a task that is not its source: evidence about an *entry*. This module's subject is a copy becoming a *task's* program:
always a *version adoption*. Five records are kept apart and are never one count (:func:`records`):

1. an abstraction was found (the store's entry: ``created_in``);
2. the entry was published (its version: ``published_at``, ``published_by``; the release that offers it);
3. a replacement was verified in a task (the store's experiment with a copy of that task: ``outcome`` ``passed``);
4. an updated program was formally adopted for the task (the step ``T<k>:transfer`` of the campaign's log, written only when
   the option ``transfer.adoption`` is not ``none``);
5. the adopted version did better on states no training saw (not this module's: the field ``evaluation`` of a version is
   always None here; the join key is ``(campaign sha256, task, bundle_hash)``).

The rule (``transfer.adoption``), for a copy ``c`` of task ``i`` registered in the round of task ``k >= i``:

* *verified*: its experiment's outcome is ``passed`` and at least one valid run of the copy's own frozen bundle met;
* *published*: the entry version the copy takes is published, in a round not after ``k``, and the entry is not withdrawn;
* *current*: the copy was made from the task's official version of that moment (``stale_base`` otherwise: two copies of one
  version are never joined by a rule; the later one is made again from the newer version by the Curator, or not at all);
* ``gate_equivalent`` adopts here. ``protected`` asks further, for every required start ``s`` of the task (its protected starts,
  :func:`friday_one.stage_challenge.protected_starts`, and every start an earlier adopted version was shown from): the first
  valid run of the copy's bundle from ``s`` met the registered outcome, and where the scene of ``s`` asks the Host for a change
  during the episode, the change came in that run AS ASKED (:func:`friday_one.retested.read`: a change that came and left
  the thing moving by itself, or the task or a part of it complete by the change alone, is no test). A first valid run that did not meet
  rejects the copy (under ``proposer.not_as_asked`` ``void``: unless its change came not as asked, or failed on the Host, which may have moved something). No valid run, or a change that did not come, came not as asked or is
  not known, leaves it ``insufficient`` with what is missing and why; ``transfer.completion`` ``allowance``
  lets the Host run the missing starts inside what the round left of its episodes (``earlier_tasks``: only for a copy of a
  task earlier than the round's own).
  It is also rejected by any other start on record from which the official version met and the copy's first valid run did not
  (a run a Curator's question made of both under one intervention is such evidence, for or against).

Every decision is a function of training records alone: the campaign's log, the tasks' logs, the store, and the records of the
runs they name. Nothing here reads a folder of an evaluation, and no role is handed a record written here. What a role meets of
an adoption is in a later round's tools alone, and rests on the versions in the log: the program a lift, a copy or a gate takes of
the task, and the words beside a unit whose code that program no longer has as recorded (next paragraph). Under ``none`` nothing is
written and nothing is read: :func:`run`, :func:`final_program`, :func:`programs` and :func:`ledger_role` give back what 1.0 had.

After an adoption a later round holds two programs of the task, and one rule says which is read ("what is read of a unit", below):
a unit of the store is a record of the program the task's own round ended with, and its code is read from that program by every
tool (:func:`unit_program`), with what the task's program of the moment has instead said beside it (:func:`since`); what is made
of the task (a lift, a copy, the original side of a gate) is made from the program the task has now (:func:`programs`). The copy
that was adopted is that program: it is the one copy cut from the program before that a gate still runs (:func:`is_copy`), so a
new version of the adopted entry is gated on the Host's own source copy beside the task's program as it stands. The copy of such a
gate was cut from the version before and is ``stale_base`` for the rule above: the new version reaches the task by the final link,
as every later version of an entry does in 1.0, or by a copy the Curator makes anew from the program the task has now.

The readers (:func:`manifest`, :func:`retrospective`, :func:`records`) open a campaign folder for reading only.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import re
import sys
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from friday_one import events, task_order

OPTION, COMPLETION = "transfer.adoption", "transfer.completion"
NONE, GATE_EQUIVALENT, PROTECTED, ALLOWANCE, EARLIER = "none", "gate_equivalent", "protected", "allowance", "earlier_tasks"
STAGE, STEP, REVISED = "transfer", "machine:transfer", "revised"
VERSIONS, RETROSPECTIVE = "friday.transfer.versions/1", "friday.transfer.retrospective/1"
PROGRAM_FILES = ("program.py", "skill_model.json", "monitor.py", "monitor_spec.json")
COPY_KINDS = ("gate", "adoption")
"""The store's experiments that run a copy of a task's program with an entry in place of the task's own code."""
RULES = {
    GATE_EQUIVALENT: "A copy of a task's program becomes the task's official program when the gate that ran it passed (the registered gate's own requirement of a `preserved` "
                     "reading, at the starts the gate drew), the entry version it takes is published and not withdrawn, and it was made from the task's official program of "
                     "that moment. It is not asked for a run from a protected start of the task.",
    PROTECTED: "As `gate_equivalent`, and for every protected start of the task (registered, ordinary, late retest, trial scene met) and every start an earlier adopted version "
               "was shown from: the first valid run of the copy's own frozen bundle from that start met the registered outcome, with the scene's change come as asked where "
               "one is asked. A first valid run that did not meet rejects (where the campaign voids a run whose change came not as asked: unless it is one); a start without such a run leaves the copy `insufficient`.",
}


# ================================================================================================ reading a campaign
def _json(path: Path | str, default: Any = None) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


class _Read:
    """A log read from its file and never written: no lock, no repair; a half-written last line is passed over."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self._kept: tuple[Any, list[dict[str, Any]], Any] | None = None

    def _load(self) -> tuple[Any, list[dict[str, Any]], Any]:
        try:
            stat = self.path.stat()
            stamp = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            return None, [], events.fold([])
        if self._kept is None or self._kept[0] != stamp:
            rows: list[dict[str, Any]] = []
            for line in self.path.read_bytes().split(b"\n"):
                if not line.strip():
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    break
            self._kept = (stamp, rows, events.fold(rows))
        return self._kept

    def read(self) -> list[dict[str, Any]]:
        return list(self._load()[1])

    def state(self) -> Any:
        return self._load()[2]


@dataclasses.dataclass
class View:
    """A campaign as this module reads it: its folder, its tasks in order, its log and the tasks' logs."""

    dir: Path
    campaign: Any
    tasks: list[str]
    campaign_log: Any
    task_log: Callable[[int], Any]

    @property
    def store(self) -> Path:
        return self.dir / "store"

    def index(self, task: Any) -> int | None:
        return self.tasks.index(task) + 1 if task in self.tasks else None

    @classmethod
    def of_dir(cls, directory: Path | str) -> View:
        """Of a campaign folder, for reading only."""
        directory = Path(directory).resolve()
        raw = _json(directory / "campaign.json")
        if not isinstance(raw, Mapping) or not isinstance(raw.get("tasks"), list):
            raise ValueError(f"{directory} holds no campaign.json of a Friday 1.0 campaign")
        log = _Read(directory / "events.jsonl")
        campaign = SimpleNamespace(raw=raw, seeds=dict(raw.get("seeds") or {}), dir=directory, tasks=[str(task) for task in task_order.met(raw, log.read())])
        logs: dict[int, _Read] = {}
        return cls(directory, campaign, list(campaign.tasks), log,
                   lambda j: logs.setdefault(j, _Read(directory / "tasks" / f"T{j}" / "events.jsonl")))

    @classmethod
    def of_machine(cls, machine: Any) -> View:
        """Of a running machine: its own logs, so that what a step just wrote is read."""
        return cls(Path(machine.campaign.dir), machine.campaign, list(machine.campaign.tasks), machine.log, lambda j: machine.tc(j).log)


def key_of(start: Any) -> str | None:
    """A start as the store names it (``<task>/seed<n>``, ``<task>/case:<label>:<case>``) from what a log keeps of it."""
    if isinstance(start, str) or start is None:
        return start
    scene = start.get("scene")
    return f"{start.get('task')}/case:{scene[0]}:{scene[1]}" if scene else f"{start.get('task')}/seed{start.get('seed')}"


def monitor_of(outputs: Mapping[str, Any]) -> str:
    """What a run's monitor did, by the record: ``working`` (at least one check did not raise), ``raised_in_every_check``,
    ``no_checks``, or ``not_on_record`` (a log of 1.0 without the fact, and no public record to read it from)."""
    told = outputs.get("monitor") if isinstance(outputs.get("monitor"), Mapping) else None
    directory = (outputs.get("run") or {}).get("directory")
    if told is None and directory and (Path(directory) / "record.jsonl").is_file():
        from friday_one import monitor_dry

        try:
            told = monitor_dry.health_of(directory)
        except (OSError, ValueError):
            told = None
    if told is None:
        return "not_on_record"
    checks, raised = int(told.get("checks") or 0), int(told.get("raised") or 0)
    return "no_checks" if not checks else "raised_in_every_check" if raised >= checks else "working"


CHANGE_WHY = {"made_and_not_as_asked": "change_not_as_asked", "made_and_not_known_whether_as_asked": "change_not_known_whether_as_asked", "did_not_come": "change_not_made", "unknown": "change_unknown",
              "made_after_the_task_was_done": "change_after_the_task_was_done", "the_host_failed_to_make_it": "change_failed_on_the_host",
              "the_host_failed_to_make_it_and_may_have_moved_something": "change_failed_on_the_host"}
"""Why a run from a start that asks the Host for a change covers nothing, by the word :func:`friday_one.retested.read` has for its change."""


def change_of(run: Mapping[str, Any], look: Any) -> tuple[str, str | None, Mapping[str, Any] | None]:
    """The change the scene of ``run`` asks the Host for, as it came in that run: the word of :func:`friday_one.retested.read`,
    the one reader of a run's change (``made``: it came as asked; ``made_and_not_as_asked``: it came and the thing went on by
    itself, or the task or a part of it was complete by the change alone; ``made_after_the_task_was_done``; ``did_not_come``; the two of a change
    the Host failed to make; ``unknown``: neither the record nor the run's files say), on whose word, and what it left. Only ``made`` is ever read as a change that came."""
    from friday_one import retested

    return retested.read(True, run, run.get("run"), run.get("host_dir"), look=look, completed=run.get("met"))


def runs_of(view: View, j: int) -> list[dict[str, Any]]:
    """Every formal run of task ``j``'s log, in the order done: who ran which frozen bundle from which start, and how it ended."""
    found = []
    for sid, outputs in view.task_log(j).state().done_with("run:"):
        if not outputs.get("formal"):
            continue
        record = outputs.get("run") or {}
        valid = bool(outputs.get("valid"))
        start = outputs.get("start") if isinstance(outputs.get("start"), Mapping) else {}  # the seed and the scene are what starts a later copy there
        found.append({"T": f"T{j}", "step": sid, "run": record.get("name"), "bundle_hash": outputs.get("bundle_hash"), "bundle": outputs.get("bundle"),
                      "seed": start.get("seed"), "scene": list(start["scene"]) if start.get("scene") else None,
                      "start": key_of(outputs.get("start")), "valid": valid, "met": bool(outputs.get("met")) if valid else None, "counted": bool(outputs.get("counted")),
                      "host_dir": record.get("host_dir"), "change_made": outputs.get("change_made"), "after_the_change": outputs.get("after_the_change"), "outputs": outputs})
    return found


def protected(view: View, i: int) -> list[dict[str, Any]]:
    """The protected starts of task ``i`` (:func:`friday_one.stage_challenge.protected_starts`, read from its log), as required starts."""
    from friday_one import stage_challenge

    tc = SimpleNamespace(log=view.task_log(i), campaign=view.campaign, task=view.tasks[i - 1], T=f"T{i}", index=i)
    found = []
    for row in stage_challenge.protected_starts(tc, None):
        scene = None if row["cases"] == "start" else [row["cases"], row["case"]]
        seed = row.get("seed")
        found.append({"start": key_of({"task": tc.task, "seed": seed, "scene": scene}), "kind": row["start_kind"], "seed": seed, "scene": scene,
                      "asks_change": "change_made" in row, "protected_by": row.get("run")})
    return found


# ================================================================================================ the candidates of a round
def experiments(view: View) -> list[dict[str, Any]]:
    found = [_json(path) for path in sorted((view.store / "experiments").glob("X*.json"))] if (view.store / "experiments").is_dir() else []
    return [told for told in found if isinstance(told, dict)]


def _episodes(found: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """The episodes each experiment took, as the store counts them (``curation.store.episodes_of``: a run counts at the
    experiment that named it first, a control on file used again is no episode, and a count a record of 1.0 kept of one phase
    only gives way to its runs). The count on the record itself is never read here."""
    from friday_one.curation.store import episodes_of

    told: dict[str, int] = {}
    named: set[Any] = set()
    for record in found:
        told[str(record.get("id"))] = int(episodes_of(record, named)["episodes"])
        named |= {run.get("run") for run in record.get("runs") or ()}
    return told


def _number(xid: Any) -> int:
    digits = re.sub(r"\D", "", str(xid))
    return int(digits) if digits else 0


def _version_of(entry: Mapping[str, Any] | None, version: Any) -> dict[str, Any]:
    return next((dict(item) for item in (entry or {}).get("versions") or () if item.get("version") == version), {})


def candidates(view: View, k: int, runs: Sequence[Mapping[str, Any]] | None = None) -> list[dict[str, Any]]:
    """The copies of accepted tasks' programs the round of task ``k`` ran in an experiment, in the order registered. Nothing is
    made for this: they are what the Curator's round left in the store, whatever this module's option. ``runs``: the formal
    runs of the tasks 1 to ``k`` when the caller has read them."""
    round_name = view.tasks[k - 1]
    by_name = {run["run"]: run for run in (runs if runs is not None else [run for j in range(1, k + 1) for run in runs_of(view, j)])}
    found, registered = [], experiments(view)
    took = _episodes(registered)
    for told in registered:
        if told.get("registered_in") != round_name or told.get("kind") not in COPY_KINDS or not told.get("copies"):
            continue
        i = view.index(told.get("task"))
        if i is None or i > k:
            continue
        copy_id = str(told["copies"][-1])
        copy = _json(view.store / "code" / "copies" / copy_id / "copy.json", {}) or {}
        entry = _json(view.store / "entries" / f"{told.get('entry')}.json", {}) or {}
        version = _version_of(entry, told.get("version"))
        readings = told.get("readings") or {}
        mine = [by_name[item["run"]] for item in told.get("runs") or () if item.get("set") in ("working", "confirmation") and item.get("run") in by_name]
        bound = (readings.get("bound") or {}).get("bundle_hash") or next((run["bundle_hash"] for run in reversed(mine) if run["bundle_hash"]), None)
        bundle = next((run["bundle"] for run in reversed(mine) if run["bundle_hash"] == bound and run["bundle"]), None)
        read = [item for name in ("working", "confirmation") for item in readings.get(name) or () if isinstance(item, Mapping)]
        published_in = view.index(version.get("published_at"))
        found.append({
            "id": f"T{i}.c{_number(told.get('id'))}", "task": told["task"], "index": i, "round": f"T{k}", "same_round": i == k,
            "experiment": told.get("id"), "experiment_kind": told.get("kind"), "entry": told.get("entry"), "entry_kind": entry.get("kind"), "entry_version": told.get("version"),
            "copy": copy_id, "copy_role": copy.get("role"), "base": copy.get("source_bundle"), "bundle": bundle, "bundle_hash": bound,
            "verified": told.get("outcome") == "passed", "outcome": told.get("outcome"),
            "published": version.get("status") in ("published", "superseded") and published_in is not None and published_in <= k,
            "entry_status": version.get("status"), "withdrawn": bool(entry.get("withdrawn")),
            "gate": {"starts": len(read), "preserved": sum(1 for item in read if item.get("reading") == "preserved"), "lost": sum(1 for item in read if item.get("reading") == "lost"),
                     "episodes": took.get(str(told.get("id")), 0)},
        })
    return found


def evidence(view: View, bundle_hash: Any, k: int, runs: Sequence[Mapping[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Every formal run of the frozen bundle ``bundle_hash`` in the logs of the tasks 1 to ``k``, in order: the runs of the
    exact version, whoever asked for them, each with what its monitor did (:func:`monitor_of`)."""
    every = runs if runs is not None else [run for j in range(1, k + 1) for run in runs_of(view, j)]
    return [{**{key: value for key, value in run.items() if key != "outputs"}, "monitor": monitor_of(run["outputs"])} for run in every if bundle_hash and run["bundle_hash"] == bundle_hash]


# ================================================================================================ the versions of a task
def _original(i: int, task: str, bundle: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    if not bundle:
        return []
    return [{"id": f"T{i}.v0", "T": i, "task": task, "kind": "original", "parent": None, "round": f"T{i}", "bundle": dict(bundle), "shown_from": [], "rolled_back": None}]


def own(view: View, j: int, final: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """The versions task ``j`` has when its own round ends, before any adoption: the program it goes on with (``final``); and
    when its Actor repaired that program on evidence found in the round (the step ``machine:repair`` of the task's log, taken),
    the program the round's copies were made of as the first version and the repair as a version of kind ``revised``: a copy
    made of the first is then ``stale_base`` and is never adopted over the Actor's repair."""
    task = view.tasks[j - 1]
    repair = view.task_log(j).state().outputs("machine:repair") or {}
    if not (repair.get("taken") and repair.get("parent") and repair.get("bundle")):
        return _original(j, task, final)
    return [*_original(j, task, repair["parent"]),
            {"id": f"T{j}.v1", "T": j, "task": task, "kind": "revised", "parent": f"T{j}.v0", "parent_bundle": dict(repair["parent"]), "round": f"T{j}", "bundle": dict(repair["bundle"]),
             "cause": {"record": "machine:repair", "source": "curation", "evidence_runs": repair.get("evidence"), "retests": repair.get("retests")},
             "shown_from": [dict(item) for item in repair.get("required_starts") or () if isinstance(item, Mapping) and item.get("start")], "rolled_back": None}]


def official(versions: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """The official version: the latest one that was not rolled back."""
    return next((dict(item) for item in reversed(list(versions)) if not item.get("rolled_back")), None)


def history(view: View, *, before: int | None = None) -> dict[str, list[dict[str, Any]]]:
    """Every task's versions in the order they became official, as the fold of the campaign's log: the versions the task's own
    round ended with (:func:`own`: the program it settled with, ``T<k>:settled``, and its Actor's repair in that round where one
    was taken), a version its Actor made in a later round should a stage ever take one (``T<k>:revised``: :func:`revised`), each
    adopted version and each rollback (``T<k>:transfer``, and at the final ``F:T<k>:official``). ``before``: only what the
    rounds before that one wrote."""
    state = view.campaign_log.state()
    told: dict[str, list[dict[str, Any]]] = {}

    def apply(record: Mapping[str, Any] | None) -> None:
        for item in (record or {}).get("rollbacks") or ():
            for version in told.get(item["task"], ()):
                if version["id"] in item["versions"]:
                    version["rolled_back"] = {"in": item["in"], "why": item["why"]}
        for item in [*((record or {}).get("revised") or ()), *((record or {}).get("adopted") or ())]:
            versions = told.setdefault(item["task"], _original(item["T"], item["task"], item.get("parent_bundle")))
            if all(version["id"] != item["id"] for version in versions):
                versions.append({**item, "rolled_back": None})

    for j, task in enumerate(view.tasks, 1):
        if before is not None and j >= before:
            break
        settled = state.outputs(f"T{j}:settled") or {}
        first = own(view, j, settled.get("final_bundle")) if settled else []
        if first:
            told[task] = first
        apply(state.outputs(f"T{j}:{REVISED}"))
        apply(state.outputs(f"T{j}:transfer"))
    if before is None:
        for j in range(1, len(view.tasks) + 1):
            apply(state.outputs(f"F:T{j}:official"))
    return told


def revised(versions: Sequence[Mapping[str, Any]], *, round_: int, bundle: Mapping[str, Any], cause: Any, shown_from: Sequence[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """The record of a version the task's own Actor made after the task settled (a repair of its program on evidence found
    during a round), for the stage that took it to write as an item of ``revised`` in the outputs of the step
    ``T<round>:revised`` of the campaign's log. It is a version by the Actor, not a replacement: no entry, no copy. From then on
    it is the official version: a copy made from the version before it is ``stale_base``, and every start of ``shown_from``
    (``{start, seed, scene, asks_change}``: where the revision was retested and met) is a required start of a later copy."""
    now = official(versions)
    if now is None:
        raise ValueError("a task without an accepted program has no version to revise")
    number = sum(1 for version in versions if version["kind"] != "original") + 1
    return {"id": f"T{now['T']}.v{number}", "T": now["T"], "task": now["task"], "kind": "revised", "parent": now["id"], "parent_bundle": now["bundle"], "round": f"T{round_}",
            "bundle": dict(bundle), "cause": cause, "shown_from": [dict(start) for start in shown_from]}


def _standing(view: View, versions: list[dict[str, Any]], where: str) -> list[dict[str, Any]]:
    """Roll back the adopted versions whose entry is withdrawn now (and those built on them): the task goes back to its latest
    version that stands, in the end the program its Actor wrote. A recorded event, never a silent change."""
    lost = None
    for position, version in enumerate(versions):
        if version["kind"] == "adopted" and not version.get("rolled_back") and bool((_json(view.store / "entries" / f"{version.get('entry')}.json", {}) or {}).get("withdrawn")):
            lost = position
            break
    if lost is None:
        return []
    gone = [version for version in versions[lost:] if not version.get("rolled_back")]
    for version in gone:
        version["rolled_back"] = {"in": where, "why": "entry_withdrawn"}
    return [{"task": versions[0]["task"], "versions": [version["id"] for version in gone], "to": (official(versions) or {}).get("id"), "in": where,
             "why": "entry_withdrawn", "entry": versions[lost].get("entry")}]


# ================================================================================================ the rule
def _coverage(required: Sequence[Mapping[str, Any]], runs: Sequence[Mapping[str, Any]], refused: frozenset[str], *, look: Any, void: bool = False) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Of the ``required`` starts: those the first valid run of the copy covers, those it does not (with why), those it lost.
    From a start that asks the Host for a change only a run whose change came AS ASKED covers (:func:`change_of`; ``look``: the
    reader of a run's files, :func:`friday_one.retested.reader`). A run that met and whose change came otherwise, or not, covers nothing
    and is named with its reason; one that did not meet is a loss, whatever became of the change, unless it counts for nothing
    (:func:`friday_one.retested.counts`: under the option ``proposer.not_as_asked`` ``void``, a run in another scene than the one asked for)."""
    from friday_one import retested

    covered, missing, lost = [], [], []
    for need in required:
        mine = [run for run in runs if run["start"] == need["start"]]
        valid = [run for run in mine if run["valid"]]
        row = {key: need.get(key) for key in ("start", "kind", "seed", "scene", "asks_change")}
        if not valid:
            why = "refused" if need["start"] in refused else "no_valid_run" if len(mine) >= 2 else "no_run"
            missing.append({**row, "why": why, "runs_not_valid": [run["run"] for run in mine]})
            continue
        first = valid[0]
        change, said_by, after = change_of(first, look) if need.get("asks_change") else (None, None, None)
        read = {} if change is None else {"change": change, "change_said_by": said_by, "change_as_asked": (after or {}).get("as_asked"),
                                          **({"after_the_change": {key: after.get(key) for key in ("goal_by_the_change", "moved_alone_cm", "taken_again", "as_asked")}} if change == "made_and_not_as_asked" and after else {})}
        if change in CHANGE_WHY and (first["met"] or retested.counts(valid=True, signs=("not_met",), change=change, strict=True, void=void) is None):
            missing.append({**row, "why": CHANGE_WHY[change], "run": first["run"], **({"met": bool(first["met"])} if change in retested.ANOTHER_SCENE else {}), **read})
        elif not first["met"]:
            lost.append({**row, "run": first["run"], **read})
        else:
            covered.append({**row, "run": first["run"], "monitor": first["monitor"], **({"change_made": True, **read} if need.get("asks_change") else {})})
    return covered, missing, lost


def _monitors(runs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The monitors of a version's evidence runs, so that an adoption on runs no monitor guarded can be told apart later."""
    told = Counter(str(run["monitor"]) for run in runs if run["valid"])
    return {**dict(sorted(told.items())), "runs": sum(told.values()), "every_run_had_a_working_monitor": bool(told) and set(told) == {"working"},
            "no_run_had_a_working_monitor": bool(told) and not told.get("working")}


def _whole(start: Mapping[str, Any]) -> dict[str, Any]:
    """A start an earlier version was shown from, as a later copy is asked for it: with the seed its key names
    (``<task>/seed<n>``) where the record kept the key alone."""
    named = re.fullmatch(r".+/seed(\d+)", str(start.get("start"))) if start.get("seed") is None and not start.get("scene") else None
    return {**start, "seed": int(named.group(1))} if named else dict(start)


def made_from(base: str | None, bundle: Mapping[str, Any] | None) -> bool:
    """Whether a copy whose record names ``base`` as the program it was made from was made from the program of ``bundle``. The one
    reading of a stale base: of an adoption here, and of a copy that is asked to run (:mod:`friday_one.curation.cut_from`)."""
    return bool(bundle) and base == bundle.get("bundle_hash")


def decide(view: View, k: int, rule: str, versions: Mapping[str, list[dict[str, Any]]], *, final: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The decisions of the round of task ``k`` under ``rule``, given every task's versions before it: a function of the
    records and of nothing else. ``final``: the round's own task's program when it is not settled yet. Under ``none`` every
    verified copy is told with what the strict rule would still need (``verified_not_adopted``); nothing is adopted."""
    versions = {task: [dict(item) for item in told] for task, told in versions.items()}
    where, round_name = f"T{k}", view.tasks[k - 1]
    if final and round_name not in versions:
        versions[round_name] = own(view, k, final)
    rollbacks = [item for task in sorted(versions) for item in _standing(view, versions[task], where)] if rule != NONE else []
    refused = frozenset(str(outputs.get("refused")) for _sid, outputs in view.task_log(k).state().done_with(f"{STAGE}:refused:"))
    rows, adopted = [], []
    from friday_one import methods, retested

    look = retested.reader(view.dir)  # what a run's own files say of the Host's change in it, where its record does not
    every = [run for j in range(1, k + 1) for run in runs_of(view, j)]
    for candidate in candidates(view, k, every):
        mine = versions.get(candidate["task"]) or []
        now = official(mine)
        row = {**candidate, "base_is_official": made_from(candidate["base"], now and now["bundle"]), "official": None if now is None else now["id"],
               "required": [], "covered": [], "missing": [], "lost": [], "evidence_runs": [], "rule": rule}
        runs = evidence(view, candidate["bundle_hash"], k, every)
        own_met = [run for run in runs if run["valid"] and run["met"]]
        if now is None:
            row.update(decision="not_considered", reason="the task has no accepted program")
        elif not candidate["verified"] or not own_met or not candidate["bundle"]:
            row.update(decision="not_verified", reason=f"the experiment's outcome is {candidate['outcome']}" if not candidate["verified"] else "no valid run of the copy's own bundle that met is on record")
        elif not candidate["published"] or candidate["withdrawn"]:
            row.update(decision="not_published", reason="the entry is withdrawn" if candidate["withdrawn"] else f"the entry version is {candidate['entry_status']}")
        elif not row["base_is_official"]:
            row.update(decision="stale_base", reason="the copy was not made from the task's official version")
        else:
            required = [] if rule == GATE_EQUIVALENT else [*protected(view, candidate["index"]),
                                                             *[{**_whole(start), "kind": version["kind"]} for version in mine if version["kind"] != "original" and not version.get("rolled_back")
                                                               for start in version.get("shown_from") or ()]]
            once: dict[str, dict[str, Any]] = {}
            for need in required:  # a start is asked once, under the first kind that asks for it
                once.setdefault(need["start"], need)
            required = list(once.values())
            covered, missing, lost = _coverage(required, runs, refused, look=look, void=methods.value(view.campaign, "proposer.not_as_asked") == "void")
            if rule != GATE_EQUIVALENT:  # and no start on record, whoever asked for the runs, from which the official version met and the copy's first valid run did not
                held = {run["start"] for run in every if run["bundle_hash"] == now["bundle"].get("bundle_hash") and run["valid"] and run["met"]}
                first: dict[str, Mapping[str, Any]] = {}
                for run in runs:
                    if run["valid"]:
                        first.setdefault(run["start"], run)
                lost += [{"start": start, "kind": "on_record", "seed": None, "scene": None, "asks_change": None, "run": run["run"]} for start, run in first.items()
                         if not run["met"] and start in held and start not in {need["start"] for need in required}]
            shown = list({item["start"]: item for item in [*({"start": run["start"], "kind": "gate", "run": run["run"], "seed": run.get("seed"), "scene": run.get("scene")} for run in own_met), *covered]}.values())
            row.update(required=required, covered=covered, missing=missing, lost=lost, evidence_runs=[{key: run[key] for key in ("run", "start", "valid", "met", "monitor", "T", "step")} for run in runs],
                       monitor=_monitors(runs))
            if lost:
                row.update(decision="rejected", reason=f"a valid run of the copy from a required start did not meet ({lost[0]['kind']})")
            elif missing:
                row.update(decision="insufficient", reason="no valid run of the copy that met is on record from: " + ", ".join(sorted({f"{item['kind']} ({item['why']})" for item in missing})))
            elif rule == NONE:
                row.update(decision="verified_not_adopted", reason="the campaign adopts no version (the 1.0 rule)")
            else:
                number = sum(1 for version in mine if version["kind"] != "original") + 1
                version = {"id": f"T{candidate['index']}.v{number}", "T": candidate["index"], "task": candidate["task"], "kind": "adopted", "parent": now["id"],
                           "parent_bundle": now["bundle"], "round": where, "bundle": dict(candidate["bundle"]), "candidate": candidate["id"], "experiment": candidate["experiment"],
                           "entry": candidate["entry"], "entry_kind": candidate["entry_kind"], "entry_version": candidate["entry_version"], "copy": candidate["copy"],
                           "copy_role": candidate["copy_role"], "shown_from": [{key: item.get(key) for key in ("start", "seed", "scene", "asks_change")} for item in shown],
                           "evidence_runs": [run["run"] for run in runs if run["valid"]], "monitor": row["monitor"], "rule": f"{OPTION}={rule}"}
                mine.append({**version, "rolled_back": None})
                versions[candidate["task"]] = mine
                adopted.append(version)
                row.update(decision="adopted", reason="every requirement of the rule is met by runs on record", version=version["id"])
            if rule == NONE and row["decision"] in ("rejected", "insufficient"):
                row["decision"] = "verified_not_adopted"
        rows.append(row)
    by = Counter(row["decision"] for row in rows)
    return {"round": where, "task": round_name, "rule": rule, "candidates": rows, "adopted": adopted, "rollbacks": rollbacks,
            "official": {task: (official(told) or {}).get("id") for task, told in sorted(versions.items())},
            "funnel": {"copies_in_an_experiment": len(rows), "verified": sum(1 for row in rows if row["verified"]), **{name: by.get(name, 0) for name in
                       ("adopted", "insufficient", "rejected", "stale_base", "not_published", "not_verified", "not_considered", "verified_not_adopted")},
                       "declined": len(rows) - by.get("adopted", 0),
                       "missing_by_kind": dict(sorted(Counter(item["kind"] for row in rows if row["decision"] == "insufficient" for item in row["missing"]).items()))}}


# ================================================================================================ the stage of the machine
def _left(machine: Any, tc: Any, k: int) -> dict[str, int]:
    """What the round left of its episode allowance (its own and what earlier rounds carried over): the Curator's counted
    runs of the task's log, this stage's among them."""
    limit = int(machine.curator_episodes(k))
    spent = sum(1 for _sid, outputs in tc.log.state().done_with("run:curator:") if outputs.get("counted"))
    return {"limit": limit, "spent": spent, "left": max(0, limit - spent)}


def cost(view: View, k: int) -> dict[str, Any]:
    """What version adoption itself added to the round of task ``k``: the episodes this stage ran (the Curator's gates are the
    round's own work, counted there). No turn has this stage, so its tokens and sessions are none by construction."""
    mine = [outputs for sid, outputs in view.task_log(k).state().done_with(f"run:curator:{STAGE}:")]
    return {"episodes": sum(1 for outputs in mine if outputs.get("counted")), "runs_not_valid": sum(1 for outputs in mine if not outputs.get("valid")),
            "runs": [(outputs.get("run") or {}).get("name") for outputs in mine], "tokens": 0, "sessions": 0, "rounds": 0}


def seconds(view: View, k: int) -> float:
    """The wall-clock of this stage in the round of task ``k``: its runs and its decision, from the steps' own times."""
    steps = view.task_log(k).state().steps
    return round(sum(float(step.done_at - step.started_at) for sid, step in steps.items()
                     if (sid.startswith(f"run:curator:{STAGE}:") or sid == STEP) and step.done_at is not None and step.started_at is not None), 3)


def _ask(told: Mapping[str, Any], *, earlier_only: bool = False) -> dict[str, Any] | None:
    """The next run that could complete a copy's evidence: of the first copy that lacks only runs, its first missing start.
    ``earlier_only``: only of a copy of a task earlier than the round's own."""
    for row in told["candidates"]:
        if row["decision"] == "insufficient" and all(item["why"] == "no_run" for item in row["missing"]) and not (earlier_only and row["same_round"]):
            return {"candidate": row["id"], "task": row["task"], "bundle": row["bundle"], **row["missing"][0]}
    return None


def run(machine: Any, tc: Any, k: int, final: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """After the round of task ``k`` and before the task settles. Under ``none``: nothing. Otherwise the round's copies are
    decided (:func:`decide`), after the runs ``transfer.completion`` allows; the decisions are the step ``machine:transfer``
    of the task's log and ``T<k>:transfer`` of the campaign's. Every effect is a step, so a kill at any point is resumed:
    a run on record is read and never made again."""
    from friday_one.episodes import EpisodeRefused
    from friday_one.machine import PURPOSE

    campaign = machine.campaign
    rule = campaign.method(OPTION)
    if rule == NONE:
        return None
    view = View.of_machine(machine)
    done = tc.log.state().outputs(STEP)
    if done is None:
        completing = rule == PROTECTED and campaign.method(COMPLETION) in (ALLOWANCE, EARLIER)
        host = tc.episodes.bind("curator", STAGE) if completing else None
        for _ in range(2 * _left(machine, tc, k)["limit"] + 2 if completing else 0):  # each pass ends in a run on record or a refusal on record
            ask = _ask(decide(view, k, rule, history(view, before=k), final=final), earlier_only=campaign.method(COMPLETION) == EARLIER)
            if ask is None or _left(machine, tc, k)["left"] <= 0:
                break
            if callable(getattr(machine, "_boundary", None)):
                machine._boundary()
            scene = None if ask["scene"] is None else tuple(ask["scene"])
            try:
                if ask["seed"] is None:  # no program can be started there: told as a refusal, and the copy stays `insufficient`
                    raise EpisodeRefused(["the_seed_of_this_start_is_not_on_record"])
                if int(ask["seed"]) in held_out(campaign):
                    raise EpisodeRefused(["a_held_out_start_is_read_by_nothing_that_adopts"])
                host.formal(ask["bundle"], machine.ports.make_start(ask["task"], int(ask["seed"]), scene), PURPOSE["frozen"] if scene is None else _trial_purpose())
            except EpisodeRefused as error:
                tc.log.once(f"{STAGE}:refused:{str(ask['bundle'].get('bundle_hash'))[:16]}:{ask['start']}",
                            lambda error=error, ask=ask: {"refused": ask["start"], "candidate": ask["candidate"], "reasons": [str(reason) for reason in getattr(error, "reasons", ())]})

        def effect() -> dict[str, Any]:
            return {**decide(view, k, rule, history(view, before=k), final=final), "completion": campaign.method(COMPLETION), "allowance": _left(machine, tc, k), "cost": cost(view, k)}

        done = machine._once(tc.log, STEP, effect, task=tc.task, rule=rule)
    machine._once(machine.log, f"T{k}:transfer", lambda: dict(done))
    return done


def held_out(campaign: Any) -> frozenset[int]:
    """The campaign's final held-out starts: no run of this module starts from one, and none is a required start."""
    return frozenset(int(seed) for seed in (getattr(campaign, "seeds", None) or {}).get("final_fresh") or ())


def _trial_purpose() -> str:
    from friday_one import stage_challenge

    return str(stage_challenge.proposer.TRIAL_PURPOSE)


def final_program(machine: Any, k: int, final: Any) -> Any:
    """The program the final verification links and runs for task ``k``: the one the task settled with (1.0) when the campaign
    adopts no version and no later version of the task is on record; otherwise its official version, the latest one that
    stands (the choice is the step ``F:T<k>:official``; a version rolled back there is a recorded event)."""
    if not final:
        return final
    view = View.of_machine(machine)
    task = view.tasks[k - 1]
    if machine.campaign.method(OPTION) == NONE and len(history(view).get(task) or ()) <= 1:
        return final  # no later version of the task is on record: 1.0, and nothing is written

    def effect() -> dict[str, Any]:
        versions = history(view).get(task) or _original(k, task, final)
        rollbacks = _standing(view, versions, "F")
        now = official(versions) or {}
        return {"task": task, "version": now.get("id"), "kind": now.get("kind"), "bundle": now.get("bundle"), "rollbacks": rollbacks, "versions": [item["id"] for item in versions]}

    told = machine._once(machine.log, f"F:T{k}:official", effect)
    return told["bundle"] if told.get("kind") in ("adopted", "revised") and told.get("bundle") else final


# ================================================================================================ the Curator's round
def programs(round_: Any) -> Callable[[str], Any]:
    """The program of a task that a round's copies are made from: under ``none`` the Actor's final one (1.0: ``round_.program``
    itself); otherwise the task's official version, so that a later replacement is built on an earlier adopted one and
    never drops it."""
    from friday_one import methods

    if methods.value(round_.campaign, OPTION) == NONE:
        return round_.program
    kept: dict[str, Any] = {}

    def of(task: str) -> Any:
        from friday_one import stage_curate
        from friday_one.curation import store as store_module

        now = official(history(View.of_dir(round_.campaign.dir)).get(task) or ())
        if now is None or now["kind"] != "adopted":
            return round_.program(task)
        name = str(now["bundle"]["bundle_hash"])
        if name not in kept:
            kept[name] = stage_curate.program_of(now["bundle"], task=task, into=round_.base / "programs-official" / store_module.slug(task) / name[:16])
            if round_.bundler is not None:
                round_.bundler.know(kept[name].directory, now["bundle"])
        return kept[name]

    return of


def adopted(round_: Any) -> dict[str, dict[str, Any]]:
    """Task -> the bundle of its official version, where that is an adopted one: the session of the program :func:`programs`
    gives of the task. Under ``none``: empty, and nothing is read."""
    from friday_one import methods

    if methods.value(round_.campaign, OPTION) == NONE:
        return {}
    now = {task: official(versions) for task, versions in history(View.of_dir(round_.campaign.dir)).items()}
    return {task: dict(version["bundle"]) for task, version in now.items() if version is not None and version["kind"] == "adopted"}


def replaced(round_: Any) -> Callable[[str, Any], bool] | None:
    """For the round's gate (``Gate.replaced``): whether the original a gate is given of a task is a copy that an adoption put
    in that task's place. Such an original is another program than the one an earlier gate of the task read, so it need not
    meet from that gate's working starts, and the gate draws others in their place (:meth:`friday_one.curation.gate.Gate.split`).
    Under ``none``: None, and the gate divides its starts as in 1.0 without asking."""
    from friday_one import methods

    if methods.value(round_.campaign, OPTION) == NONE:
        return None

    def of(task: str, original: Any) -> bool:
        now = adopted(round_).get(task)
        return now is not None and now.get("bundle_hash") == getattr(original, "bundle", None)

    return of


# ================================================================================================ what is read of a unit
# The rule. A unit of the store is a record of the program it was recorded from, the one the task's own round ended with, and the
# store names that program beside the units. Every reader of a unit's code reads it from that program, whatever version is
# official now; what is MADE of a task (a lift, a copy, the original of a gate) is made from the program the task has now, and an
# answer about a unit whose code is not the same there says so (:data:`SINCE`).
SINCE = ("A unit is told as it was recorded, from the program its task ended with. Where `since_recorded` stands, the Host has since put a copy that passed its gate in "
         "that program's place (`copy`; `show` gives it): `not_defined` are the functions of the unit that the task's program no longer defines, `taken_from_the_library` "
         "the entry and the version it calls instead, `differs` the functions whose code is another there. A lift or a copy is made from the program the task has now.")
"""What a session reads, once an answer, beside the units whose code the task's program of the moment does not have as it was recorded."""
SINCE_KEY, SINCE_MEANS = "since_recorded", "since_recorded_means"


class Recorded:
    """Under ``transfer.adoption``, for the tools of one round: the program a task's units are a record of, and the adopted
    versions that stand between it and the program the task has now."""

    def __init__(self, round_: Any) -> None:
        self.round = round_

    def program(self, task: str) -> Any:
        """The program the task's own round ended with (``KeyError``: it ended without an accepted one)."""
        return self.round.program(task)

    def adopted(self, task: str) -> list[dict[str, Any]]:
        """The adopted versions of the task that stand, in the order they became official."""
        return [dict(version) for version in history(View.of_dir(self.round.campaign.dir)).get(task) or () if version["kind"] == "adopted" and not version.get("rolled_back")]

    def in_place(self, task: str, program: Any) -> bool:
        """Whether ``program`` is the copy an adoption put in the place of the task's program (:func:`replaced`)."""
        return replaced(self.round)(task, program)


def recorded(round_: Any) -> Recorded | None:
    """What the round's tools read a task's units from (``Curation.recorded``). Under ``none``: None, and every reader reads the
    one program the task has, as in 1.0."""
    from friday_one import methods

    return None if methods.value(round_.campaign, OPTION) == NONE else Recorded(round_)


def unit_program(cur: Any, task: str) -> Any:
    """The program the function and skill units of ``task`` are read from: the one they were recorded from. Refused as every
    reading of the task is (``cur.program`` with ``reading``); at the 1.0 rule, and for a task without an accepted program, that
    program itself."""
    frozen = cur.program(task, reading=True)
    given = getattr(cur, "recorded", None)
    return frozen if given is None or not cur.accepted(task) else given.program(task)


def _functions(program: str) -> dict[str, str]:
    """The functions at the top level of a program's text, each as its syntax tree reads."""
    import ast

    try:
        return {node.name: ast.dump(node) for node in ast.parse(program).body if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)}
    except SyntaxError:
        return {}


def _since(cur: Any, given: Recorded, task: str) -> dict[str, Any] | None:
    """What the program ``task`` has now does not have as its units were recorded, read once a round; None where the task's
    program is the one they were recorded from."""
    was, now = given.program(task), cur.programs(task)
    if was.bundle == now.bundle:
        return None
    before, after = _functions(was.program), _functions(now.program)
    taken: dict[str, dict[str, Any]] = {}
    last = None
    for version in given.adopted(task):
        try:
            copy, entry = cur.code.copy(str(version["copy"])), cur.store.entry(str(version["entry"]))
        except (FileNotFoundError, KeyError):
            continue
        last = str(version["copy"])
        for name in copy.removed:  # a copy the Curator wrote may drop a function for another reason: only what the entry holds and the program calls is "taken"
            if _holds(cur, version, copy, task, str(name), now):
                taken.setdefault(str(name), {"entry": entry["id"], "name": entry["name"], "version": str(version.get("entry_version"))[:12]})
    skills = [{str(item.get("name")): item for item in (program.model() or {}).get("skills") or () if isinstance(item, Mapping)} for program in (was, now)]
    return {"copy": last, "not_defined": {name for name in before if name not in after}, "differs": {name for name in before if name in after and before[name] != after[name]},
            "taken": taken, "undeclared": {name for name, element in skills[0].items() if skills[1].get(name) != element}}


def _holds(cur: Any, version: Mapping[str, Any], copy: Any, task: str, name: str, now: Any) -> bool:
    """Whether the entry of an adopted version holds the code of the function ``name`` of ``task`` and the task's program calls
    it in that function's place. The Host's own copy says what its lift moved (``difference``). A copy the Curator wrote does
    not: there, only where the entry was lifted from this task, the lift gave ``name`` a library name, and the program the
    task has now (its text or its declaration) names it."""
    moved = (getattr(copy, "difference", None) or {}).get("renamed")
    if moved is not None:
        return name in moved
    try:
        draft = cur.code.draft(str(version.get("entry_version")))
    except (FileNotFoundError, KeyError):
        return False
    given = dict(draft.renamed or {}).get(name) if str(draft.lifted_from or "").rpartition(":")[0] == task else None
    return given is not None and re.search(rf"(?<![A-Za-z0-9_]){re.escape(str(given))}(?![A-Za-z0-9_])", f"{now.program}\n{now.declaration or ''}") is not None


def since(cur: Any, unit: Mapping[str, Any], *, told: bool = True) -> dict[str, Any]:
    """What an answer about a function or a skill unit adds where the task's program of the moment does not have the unit's code as
    it was recorded: ``{SINCE_KEY: {...}}``, with :data:`SINCE` unless the answer says it once for several (``told`` false,
    :func:`since_told`); ``{}`` where the program has it, for a unit of another kind, and always at the 1.0 rule (``cur.recorded``
    is None there)."""
    given = getattr(cur, "recorded", None)
    if given is None or unit.get("kind") not in ("function", "skill") or not cur.accepted(unit["task"]):
        return {}
    key = (SINCE_KEY, unit["task"])
    if key not in cur.pieces:
        cur.pieces[key] = _since(cur, given, unit["task"])
    found = cur.pieces[key]
    if found is None:
        return {}
    names = [str(unit["name"])] if unit["kind"] == "function" else [str(name) for name in unit.get("own_functions") or ()]
    gone, differs = [name for name in names if name in found["not_defined"]], [name for name in names if name in found["differs"]]
    declared = unit["kind"] == "skill" and str(unit.get("skill") or unit["name"]) in found["undeclared"]
    if not (gone or differs or declared):
        return {}
    return {SINCE_KEY: {**({"told": SINCE} if told else {}), "copy": found["copy"], "not_defined": gone,
                        "taken_from_the_library": [{"function": name, **found["taken"][name]} for name in gone if name in found["taken"]], "differs": differs,
                        **({"its_element_of_the_declaration": "differs"} if declared else {})}}


def since_told(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """:data:`SINCE` once for an answer whose rows carry :func:`since` without it; ``{}`` where none does."""
    return {SINCE_MEANS: SINCE} if any(SINCE_KEY in row for row in rows) else {}


def since_of(cur: Any, refs: Any) -> dict[str, Any]:
    """:func:`since` of the units among ``refs`` (unit refs, entry names and labels as an answer lists them), by ref, with
    :data:`SINCE` once: for an answer that speaks of several. ``{}`` where none has anything to add."""
    if getattr(cur, "recorded", None) is None:
        return {}
    found = {}
    for ref in dict.fromkeys(str(ref) for ref in refs if isinstance(ref, str) and ":" in ref):
        try:
            found.update({ref: one[SINCE_KEY] for one in [since(cur, cur.store.unit(ref), told=False)] if one})
        except KeyError:
            continue
    return {SINCE_KEY: {"told": SINCE, "units": found}} if found else {}


def is_copy(program: Any, copy: Any) -> bool:
    """Whether ``program``, the program a task has now, is ``copy`` itself as the Host froze it in the task's place: the same
    program text and the same declaration. Such a copy is not one "cut from a program the task no longer has"
    (:mod:`friday_one.curation.cut_from`): run beside the task's program it differs from it in the version of the entry alone,
    which is what a gate of that entry reads."""
    return program.program == copy.program and program.declaration == copy.declaration


# Two tools of the Curator read runs made of a task's program as that task's own: a question is run beside a trial or a retest of
# it under a change of the scene (:mod:`friday_one.inquiry`), a replay compares on the recorded facts of its runs
# (:mod:`friday_one.curation.replay`). A copy that an adoption put in a task's place has none of either: the runs it was put there
# on were made of it as a copy. Neither tool takes those (that would change what counts as evidence there); each says what is the
# case in the place of a reason that would read as if nothing were on record of the program.
NO_TRIAL = "the_tasks_program_is_now_a_copy_put_in_its_place_on_runs_made_of_it_as_a_copy_and_a_question_is_run_only_beside_a_trial_or_a_retest_under_a_change_of_the_scene"
"""The reason of ``inquire`` where no run can be made beside the task's program because that program is an adopted copy."""
NOT_COMPARED = ("this task's program is now a copy that the Host put in its place after it passed its gate. The runs it was put there on were made of it as a copy, and "
                "this comparison reads runs made of a task's program as that task's own: it has none of this one to read, and nothing is compared")
"""The reason of a replay that has no run to read because the task's program is an adopted copy."""


def stands_in(cur: Any, task: str, program: Any) -> bool:
    """For the words of those two reasons: whether ``program`` is the copy an adoption put in the place of the program of
    ``task``. At the 1.0 rule (``Curation.recorded`` is None): False, and nothing is read."""
    given = getattr(cur, "recorded", None)
    return given is not None and bool(given.in_place(task, program))


def ledger_role(round_: Any, run: Any, task: str, program_role: str) -> str:
    """The role a run is entered in the ledger with: a run of an adopted copy is a run of a copy the curation made, whoever
    asked for it, and never counts as a program an Actor wrote (rule V's independent route). Under ``none``: as given."""
    from friday_one import methods

    if program_role != "own_frozen" or methods.value(round_.campaign, OPTION) == NONE:
        return program_role
    summary = getattr(run, "summary", None) or {}
    ran = summary.get("bundle_hash") if isinstance(summary, Mapping) else None
    for version in history(View.of_dir(round_.campaign.dir)).get(task) or ():
        if version["kind"] == "adopted" and ran and version["bundle"].get("bundle_hash") == ran:
            return str(version.get("copy_role") or "copy_curator")
    return program_role


# ================================================================================================ identities
def _sha(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def identity(bundle: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """What a third party can check of a frozen bundle from disk: its handed-over files, the package its hand-over names, the
    library code it reaches (``takes``), and ``effective_digest``: the digest of what can run of it
    (:func:`friday_one.curation.allocation.control_digest`'s rule: its own files, the library's catalog, the library
    statements the program, its declaration or the catalog reach by name; a skill's wiring is part of the declaration)."""
    if not bundle or not bundle.get("session_dir"):
        return None
    import ast

    from friday_one.curation import allocation, lift

    session = Path(str(bundle["session_dir"]))
    out = session / "actor_out"
    files = {name: _sha(out / name) for name in PROGRAM_FILES if (out / name).is_file()}
    handover = _json(session / "handover.json", {}) or {}
    label = (handover.get("package") or {}).get("label")
    package = Path(str(bundle.get("package_dir") or session.parent / "packages" / str(label))) if label else None  # a checkpoint's manifest names another folder
    told = {"label": bundle.get("label"), "bundle_hash": bundle.get("bundle_hash"), "session_dir": str(session), "files": files,
            "made_by": "relink" if handover.get("relinked") else "curation" if (handover.get("submission") or {}).get("made_by") == "curation" else "actor",
            "package": label, "package_dir": None if package is None else str(package), "takes": [], "effective_digest": None}
    if "program.py" not in files:
        return {**told, "why": "the session's program is not on disk"}
    try:
        catalog = _json(package / lift.MODEL_FILE, {}) if package is not None else {}
        named = {node.id for node in ast.walk(ast.parse((out / "program.py").read_text(encoding="utf-8"))) if isinstance(node, ast.Name)} | set(allocation._texts(catalog))
        if (out / "skill_model.json").is_file():
            named |= set(allocation._texts(_json(out / "skill_model.json", {})))
        tree = ast.parse("\n\n".join(path.read_text(encoding="utf-8") for path in sorted(package.glob("*.py")))) if package is not None and package.is_dir() else ast.Module(body=[], type_ignores=[])
        reached = {id(node) for node in lift.closure(tree, sorted(named))} | {id(node) for node in tree.body if not isinstance(node, ast.FunctionDef) and lift._bound_names([node]) & named}
        code = [ast.unparse(node) for node in tree.body if id(node) in reached]
        told["takes"] = sorted([node.name, hashlib.sha256(ast.unparse(node).encode("utf-8")).hexdigest()] for node in tree.body if id(node) in reached and isinstance(node, ast.FunctionDef))
        told["effective_digest"] = hashlib.sha256(json.dumps([files, catalog, code], sort_keys=True).encode("utf-8")).hexdigest()
    except (OSError, SyntaxError, ValueError) as error:
        told["why"] = f"{type(error).__name__}: {str(error)[:300]}"
    return told


def same(a: Mapping[str, Any] | None, b: Mapping[str, Any] | None) -> dict[str, Any]:
    """Whether two versions are identical in program and effective dependencies, and on what the answer rests."""
    one, two = (a or {}).get("bundle") or {}, (b or {}).get("bundle") or {}
    if one.get("bundle_hash") and one.get("bundle_hash") == two.get("bundle_hash"):
        return {"identical": True, "basis": "bundle_hash", "differs_in": []}
    if one.get("effective_digest") and one.get("effective_digest") == two.get("effective_digest"):
        return {"identical": True, "basis": "effective", "differs_in": []}
    differs = [name for name in PROGRAM_FILES if (one.get("files") or {}).get(name) != (two.get("files") or {}).get(name)]
    takes_one, takes_two = dict(map(tuple, one.get("takes") or ())), dict(map(tuple, two.get("takes") or ()))
    differs += [f"library_code:{name}" if name in takes_one and name in takes_two else f"takes:{name}" for name in sorted(set(takes_one) | set(takes_two)) if takes_one.get(name) != takes_two.get(name)]
    return {"identical": False, "basis": None, "differs_in": differs or ["library_catalog_or_statements"]}


def check_version(version: Mapping[str, Any]) -> list[str]:
    """What of ``version`` is not what the disk holds now; empty when every hash is the manifest's."""
    kept = version.get("bundle") or {}
    now = identity(kept) or {}
    return [f"{version.get('id')}: {name} differs from the disk" for name in ("files", "takes", "effective_digest", "package") if kept.get(name) != now.get(name)]


def _public(version: Mapping[str, Any] | None, *, until: Any = None) -> dict[str, Any] | None:
    if version is None:
        return None
    told = version.get("cause") if version["kind"] == "revised" else None
    cause = None if version["kind"] != "revised" else dict(told) if isinstance(told, Mapping) and told.get("record") else {"cause": told, "record": f"{version['round']}:{REVISED}"}
    adoption = None if version["kind"] != "adopted" else {"record": f"{version['round']}:transfer", **{key: version.get(key) for key in
                 ("candidate", "entry", "entry_kind", "entry_version", "experiment", "copy", "copy_role", "evidence_runs", "monitor", "rule", "shown_from")}}
    return {"id": version["id"], "task": version["task"], "kind": version["kind"], "parent": version.get("parent"), "official_after": version.get("round"), "official_until": until,
            "rolled_back": version.get("rolled_back"), "bundle": identity(version.get("bundle")) or version.get("bundle"), "adoption": adoption, **({"revision": cause} if cause else {}), "evaluation": None}


def _campaign(view: View) -> dict[str, Any]:
    raw = getattr(view.campaign, "raw", {}) or {}
    return {"dir": str(view.dir), "name": raw.get("name"), "tag": raw.get("tag"), "format": "one", "sha256": _sha(view.dir / "campaign.json"),
            "evaluation_version": raw.get("evaluation_version"), "framework": raw.get("framework")}


def kept(view: View, k: int, settled: Mapping[str, Any]) -> dict[str, Any] | None:
    """The program kept of a task that ended without an accepted one, for the manifest's row of that task: the one rule of
    ``friday_one.outcome`` (``kept_of``) when that module is there, else what the task settled with (``kept_program``), else the
    Host's last submission. It is no version: never official, never a candidate of an adoption, never relinked here."""
    try:
        from friday_one import outcome
    except ImportError:
        outcome = None
    if outcome is not None:
        told = outcome.kept_of(view.dir, k) or {}
        bundle, facts = told.get("bundle"), {"kept_rule": told.get("rule"), "kept_recorded": told.get("recorded"), "is_last_submission": told.get("is_last_submission")}
    else:
        submitted = (_json(view.store / "curation" / "submitted.json", {}) or {}).get(view.tasks[k - 1])
        bundle = settled.get("kept_program") or submitted
        facts = {"kept_rule": settled.get("kept_rule") or ("last" if bundle else None), "kept_recorded": bool(settled.get("kept_program")), "is_last_submission": None if settled.get("kept_program") else bool(bundle)}
    if not bundle:
        return None
    return {"kind": "last_submission", "task": view.tasks[k - 1], "bundle": identity(bundle) or dict(bundle), **facts, "evaluation": None}


def manifest(campaign_dir: Path | str, *, checkpoint: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """``friday.transfer.versions/1``: for every task the versions it had and which was official after which round, as the
    campaign's own log has it (the prospective record). Read-only; ``evaluation`` is None in every version.

    ``checkpoint``: ``{"tasks_recorded": n, "sha256": <of the checkpoint's own manifest>}`` for the manifest of an immutable
    checkpoint of the campaign after its first ``n`` tasks. Only what the rounds of those tasks wrote is read; a task's
    ``final`` is then the version that was official at the checkpoint, as it was frozen (``final_link`` ``as_frozen``: the
    relink with the last release is the campaign's end and no part of a checkpoint), and the block is repeated in the file."""
    from friday_one import methods

    view = View.of_dir(campaign_dir)
    state = view.campaign_log.state()
    limit = None
    if checkpoint is not None:
        limit = int(checkpoint.get("tasks_recorded") or 0)
        if not checkpoint.get("sha256") or limit < 1 or state.outputs(f"T{limit}:settled") is None:
            raise ValueError("a checkpoint names the digest of its own manifest and a number of tasks whose rounds the campaign has settled")
    told = history(view, before=None if limit is None else limit + 1)
    value = methods.value(view.campaign, OPTION)
    tasks, through = [], None
    for k, task in enumerate(view.tasks, 1):
        settled = state.outputs(f"T{k}:settled")
        if settled is None or (limit is not None and k > limit):
            break
        through = f"T{k}"
        versions = [dict(item) for item in told.get(task) or ()]
        timeline = [{"after": item["round"], "version": item["id"], "why": item["kind"]} for item in versions]
        for item in versions:
            if item.get("rolled_back"):
                timeline.append({"after": item["rolled_back"]["in"], "version": item["id"], "why": "rolled_back"})
        at_end = [item for item in versions if int(str(item["round"])[1:]) <= k]
        task_end, last = official(at_end), official(versions)
        relink = {} if limit is not None else state.outputs(f"F:T{k}:relink") or {}
        final = last if limit is not None else None
        if last is not None and relink.get("bundle"):
            same_bundle = relink["bundle"].get("bundle_hash") == last["bundle"].get("bundle_hash")
            final = last if same_bundle else {"id": f"{last['id']}+{relink.get('library')}", "T": k, "task": task, "kind": "relinked", "parent": last["id"], "round": "F", "bundle": relink["bundle"]}
            if not same_bundle:
                versions.append(final)
                timeline.append({"after": "F", "version": final["id"], "why": "relinked"})
        shown = [_public(item) for item in versions]
        by_id = {item["id"]: item for item in shown}
        kept_program = None if last is not None else kept(view, k, settled)
        tasks.append({"T": f"T{k}", "index": k, "task": task, "outcome": "resolved" if settled.get("resolved") else "unresolved",
                      "task_end": None if task_end is None else task_end["id"], "final": None if final is None else final["id"],
                      "final_link": None if final is None else "relinked" if final.get("kind") == "relinked" else "as_frozen",
                      **({} if final is not None else {"final_why": "unresolved" if last is None else "no final relink is on record"}),
                      "identical_task_end_final": None if task_end is None or final is None else same(by_id[task_end["id"]], by_id[final["id"]]),
                      "versions": shown, "official": timeline,
                      "library": {"authored_with": settled.get("authored_with"), "released_after": settled.get("released_after"), "final": (relink.get("final_release") if relink else None)},
                      "last_submission": kept_program,
                      "last_submission_why": None if kept_program is not None else "the task has an accepted program: its versions are listed" if last is not None
                      else "the task ended without an accepted program, and no program of it is on record as kept or as submitted"})
    return {"schema": VERSIONS, "retrospective": False, "campaign": _campaign(view), "mechanism": {"option": OPTION, "value": value, "ran_with_version_adoption": value != NONE},
            "complete": state.is_done("C:done") and limit is None, "through": through, "checkpoint": None if limit is None else {"tasks_recorded": limit, "sha256": str(checkpoint["sha256"])},
            "final_release": None if limit is not None else (state.outputs("F:done") or {}).get("library"), "tasks": tasks}


def retrospective(campaign_dir: Path | str, rule: str = PROTECTED) -> dict[str, Any]:
    """``friday.transfer.retrospective/1``: what ``rule`` would have adopted from the campaign's own training records, round after
    round, had it been in force (no run is made, so ``protected`` is read on the runs on record alone). Never a record of what was
    official: every version here is a would-be one."""
    from friday_one import methods

    if rule not in RULES:
        raise ValueError(f"a retrospective rule is one of {', '.join(RULES)}")
    view = View.of_dir(campaign_dir)
    state = view.campaign_log.state()
    versions: dict[str, list[dict[str, Any]]] = {}
    rounds = []
    for k, task in enumerate(view.tasks, 1):
        settled = state.outputs(f"T{k}:settled")
        if settled is None:
            break
        told = decide(view, k, rule, versions, final=settled.get("final_bundle"))
        for item in told["rollbacks"]:
            for version in versions.get(item["task"], ()):
                if version["id"] in item["versions"]:
                    version["rolled_back"] = {"in": item["in"], "why": item["why"]}
        if settled.get("final_bundle"):
            versions.setdefault(task, own(view, k, settled["final_bundle"]))
        for item in told["adopted"]:
            versions[item["task"]].append({**item, "id": item["id"].replace(".v", ".r"), "rolled_back": None})
        rounds.append(told)
    tasks = []
    for k, task in enumerate(view.tasks[:len(rounds)], 1):
        mine = versions.get(task) or []
        rows = [{**row, "decision": "would_adopt" if row["decision"] == "adopted" else row["decision"]} for told in rounds for row in told["candidates"] if row["task"] == task]
        tasks.append({"T": f"T{k}", "task": task, "outcome": "resolved" if mine else "unresolved", "chain": [item["id"] for item in mine],
                      "would_be_task_end": _would(official([item for item in mine if int(str(item["round"])[1:]) <= k])), "would_be_final": _would(official(mine)), "candidates": rows})
    every = [row for item in tasks for row in item["candidates"]]
    by = Counter(row["decision"] for row in every)
    return {"schema": RETROSPECTIVE, "retrospective": True, "rule": {"option": OPTION, "value": rule, "module_sha256": _sha(Path(__file__)), "text": RULES[rule]},
            "campaign": {**_campaign(view), "ran_with": methods.value(view.campaign, OPTION)}, "through": f"T{len(rounds)}" if rounds else None, "tasks": tasks,
            "counts": {"candidates": len(every), "verified": sum(1 for row in every if row["verified"]), **{name: by.get(name, 0) for name in ("would_adopt", "insufficient", "rejected",
                       "stale_base", "not_published", "not_verified", "not_considered")}, "tasks_with_a_would_be_version": sum(1 for item in tasks if len(item["chain"]) > 1),
                       "by_missing": dict(sorted(Counter(item["kind"] for row in every if row["decision"] == "insufficient" for item in row["missing"]).items())),
                       "gate_episodes_of_the_copies": sum(row["gate"]["episodes"] for row in every),
                       "tasks_considered": len({(row["round"], row["task"]) for row in every}), "earlier_tasks_considered": len({(row["round"], row["task"]) for row in every if not row["same_round"]}),
                       "candidates_of_an_earlier_task": sum(1 for row in every if not row["same_round"]), "verification_results_reused": _reused(every)["count"]}}


def _would(version: Mapping[str, Any] | None) -> dict[str, Any] | None:
    told = _public(version)
    return None if told is None else {**told, "kind": "original" if told["kind"] == "original" else "would_be"}


def _reused(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The verification results on record that decisions read and did not ask for again: the valid runs of a copy's own frozen
    bundle that another stage made (the gate's, a challenge's, a question's), for the copies whose decision rested on runs."""
    decided = [row for row in rows if row.get("decision") in ("adopted", "would_adopt", "insufficient", "rejected")]
    runs = {run["run"] for row in decided for run in row.get("evidence_runs") or () if run.get("valid") and not str(run.get("step")).startswith(f"run:curator:{STAGE}:")}
    return {"count": len(runs), "required_starts_met_by_a_run_on_record": sum(1 for row in decided for item in row.get("covered") or () if item.get("run") in runs),
            "what": "valid runs of a copy's own frozen bundle made by another stage, read as evidence by a decision of this one; no episode was made for them"}


def records(campaign_dir: Path | str) -> dict[str, Any]:
    """The five records of backward transfer, each counted by itself and never joined, whatever the campaign's option: the
    first three are what every campaign's store holds, the fourth is this module's step, the fifth is not this module's. Beside
    them what was looked at and made on the way (``tasks_considered``, ``candidates_constructed``: every campaign's store), and
    what the step read without a run (``verification_results_reused``: None where the campaign adopted by no rule)."""
    view = View.of_dir(campaign_dir)
    state = view.campaign_log.state()
    every = experiments(view)
    pairs = sorted({(r, t) for told in every if told.get("kind") in COPY_KINDS and (r := view.index(told.get("registered_in"))) and (t := view.index(told.get("task")))})
    copies = [told for path in sorted((view.store / "code" / "copies").glob("*/copy.json")) if isinstance(told := _json(path), dict)] if (view.store / "code" / "copies").is_dir() else []
    run_in: dict[str, Mapping[str, Any]] = {}
    for told in every:
        for name in told.get("copies") or ():
            run_in.setdefault(str(name), told)
    steps = [told for k in range(1, len(view.tasks) + 1) if (told := state.outputs(f"T{k}:transfer")) is not None]
    entries = [told for path in sorted((view.store / "entries").glob("E*.json")) if isinstance(told := _json(path), dict)] if (view.store / "entries").is_dir() else []
    verified = [told for told in experiments(view) if told.get("kind") in COPY_KINDS and told.get("copies") and told.get("outcome") == "passed"]
    earlier = [told for told in verified if (view.index(told.get("task")) or 0) < (view.index(told.get("registered_in")) or 0)]
    adopted = [item for k in range(1, len(view.tasks) + 1) for item in (state.outputs(f"T{k}:transfer") or {}).get("adopted") or ()]
    return {"tasks_considered": {"count": len(pairs), "of_an_earlier_task": sum(1 for r, t in pairs if t < r), "tasks": len({t for _r, t in pairs}),
                                 "pairs": [{"in": f"T{r}", "task": f"T{t}"} for r, t in pairs],
                                 "what": "pairs of a round and a task of which the round registered an experiment that runs a copy of the task's program with an entry"},
            "candidates_constructed": {"count": len(copies), "run_in_an_experiment": sum(1 for told in copies if str(told.get("id")) in run_in),
                                       "of_an_earlier_task": sum(1 for told in copies if (x := run_in.get(str(told.get("id")))) and (view.index(told.get("task")) or 0) < (view.index(x.get("registered_in")) or 0)),
                                       "by_role": dict(sorted(Counter(str(told.get("role")) for told in copies).items())),
                                       "what": "copies of a task's program in the store, made by the round whatever the campaign's rule; none is made for an adoption"},
            "verification_results_reused": _reused([row for told in steps for row in told.get("candidates") or ()]) if steps
            else {"count": None, "why": "the campaign adopted by no rule: no decision read a run"},
            "abstraction_found": {"count": len(entries), "entries": [{"entry": told.get("id"), "kind": told.get("kind"), "in": told.get("created_in")} for told in entries]},
            "entry_published": {"count": sum(1 for told in entries if any(item.get("published_at") for item in told.get("versions") or ())),
                                "versions": [{"entry": told.get("id"), "version": item.get("version"), "in": item.get("published_at"), "by": item.get("published_by")}
                                             for told in entries for item in told.get("versions") or () if item.get("published_at")]},
            "replacement_verified": {"count": len(verified), "in_an_earlier_task": len(earlier),
                                     "experiments": [{"experiment": told.get("id"), "kind": told.get("kind"), "task": told.get("task"), "in": told.get("registered_in"), "entry": told.get("entry")} for told in verified]},
            "version_adopted": {"count": len(adopted), "of_an_earlier_task": sum(1 for item in adopted if int(str(item["round"])[1:]) > int(item["T"])),
                                "versions": [{"version": item["id"], "task": item["task"], "in": item["round"], "candidate": item["candidate"]} for item in adopted]},
            "improved_on_independent_states": {"count": None, "why": "not this module's record: it is joined by (campaign sha256, task, bundle_hash) and never read here"},
            "cost_of_version_adoption": {f"T{k}": {**cost(view, k), "wall_clock_s": seconds(view, k), "model_calls": 0, "budget_tokens": 0, "usage_tokens": 0}
                                         for k in range(1, len(view.tasks) + 1) if state.outputs(f"T{k}:transfer") is not None}}


# ================================================================================================ the command line
def verify(told: Mapping[str, Any]) -> list[str]:
    return [finding for task in told.get("tasks") or () for version in task.get("versions") or () for finding in check_version(version)]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m friday_one.transfer", description="The versions of a campaign's tasks, read from its folder (nothing is written into it).")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("manifest", "retrospect", "records"):
        one = commands.add_parser(name)
        one.add_argument("campaign_dir")
        one.add_argument("--out", required=True)
        if name == "retrospect":
            one.add_argument("--rule", default=PROTECTED, choices=sorted(RULES))
        if name == "manifest":
            one.add_argument("--checkpoint", help="the checkpoint's own manifest file: its digest is repeated")
            one.add_argument("--tasks-recorded", type=int, help="the number of tasks the checkpoint records")
    commands.add_parser("verify").add_argument("file")
    asked = parser.parse_args(argv)
    if asked.command == "verify":
        findings = verify(json.loads(Path(asked.file).read_text(encoding="utf-8")))
        print("\n".join(findings) if findings else "every hash is the disk's")
        return 1 if findings else 0
    directory, out = Path(asked.campaign_dir).resolve(), Path(asked.out).resolve()
    if directory == out or directory in out.parents:
        print("the file is written outside the campaign's folder", file=sys.stderr)
        return 2
    if asked.command == "manifest" and bool(asked.checkpoint) != bool(asked.tasks_recorded):
        print("a checkpoint is named by its manifest file and by the number of tasks it records, both", file=sys.stderr)
        return 2
    of = {"tasks_recorded": asked.tasks_recorded, "sha256": _sha(Path(asked.checkpoint))} if asked.command == "manifest" and asked.checkpoint else None
    told = manifest(directory, checkpoint=of) if asked.command == "manifest" else records(directory) if asked.command == "records" else retrospective(directory, asked.rule)
    out.write_text(json.dumps(told, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
