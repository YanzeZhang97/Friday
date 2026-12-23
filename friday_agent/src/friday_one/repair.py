"""A failure of a task's own frozen program that the runs of its curation round find (Friday 1.0.1, option ``inquiry.repair``).

Framework 0.60.0 read every run of a Curator's check that ran the program of a task as it was frozen by the registered signs, and
a sign went to that task's Actor as a revision with an allowance of its own (``cycle_five`` rule 1, ``LATE_REVISIONS`` = 1).
Friday 1.0 has no Actor session during curation and spends its one late revision on the run from the ordinary start; a start of
the gate's pool the original does not meet from is "not eligible" (``curation.gate.Gate.eligibility``) and nobody is told. This
module restores the path, with three differences:

* **One allowance.** The registered revisions after the freeze (``budgets.challenge.revisions`` + ``late_revisions``, 3) are
  counted together; the curation may use what the challenge and the ordinary start left of them, and at most :data:`TURNS` of
  it. Nothing is added, and the two earlier stages are what they were.
* **A failure is shown twice before it costs a session.** The gate's run of an original is recorded lean and made once. The Host
  runs the program from the failing start once more, recorded whole (an episode of the round's allowance, no token): a failure
  that does not show again is recorded and handed to nobody, by the standard the gate holds a copy to (not met twice is lost).
* **What is not attempted is on record.** Every failing start ends as a ``repair_opportunity``: ``repaired``, or
  ``outstanding`` with the reason (no revision left, not shown again, no episode to confirm, the program of an earlier task,
  the revision not taken), in the task's log and in ``<store>/curation/repairs.json`` for later rounds and the report.

Whose a failure is (:func:`attribution`): the **original program** when a valid run of the task's own frozen program (its own
library as frozen, no draft linked, nothing disabled) shows a registered sign; a **candidate alone** when a copy does not meet
from a start the original met from (the gate's own finding, the Curator's to repair: never the Actor's); **undetermined** when
the original has no valid run there; a **control** (an entry disabled) is expected to fail and is nobody's failure.

The revision is the Actor's challenge revision in the stage :data:`STAGE` (``stage_develop.run_challenge_turn``: the same fixed
message, quotas and token ceiling; no word here reaches a role). It is retested from the failing start, every start the program
had a valid run from, the gate's starts it met from, and every protected start, and replaces the frozen program by the rule that
decides every revision of the challenge and by its functions (``stage_challenge.marked``, ``stage_challenge.decision``); else the
earlier program stands. What a retest counts as, for the revision or against it, is the framework's one answer per run
(``friday_one.retested.counts`` under the campaign's ``proposer.change_rule`` and ``proposer.not_as_asked``): by it a failing start
is ``repaired``, and by it a start is one the revision is shown from. This module reads no run's outcome or change to decide either.

A revision that is taken is the task's answer from then on (``machine:settle``, the final verification, the version history),
and the store follows it (``stage_curate.Round.follow``, the step :data:`FOLLOWED`): ``finals.json`` names it, its runs are entered
as every run of the task is, and its units are the task's, so that every later copy of the task is made from the official program.
What the round read stays as it was read: its gate's readings are of the parent, and so are the copies it made. That step's record
names those copies, the units whose code the revision changed under a kept disposition, and the units it added: no round is yet asked
to look at them again, and a gate that runs such a copy again pairs it with the revision (a limit, told where it is handed back).
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from friday_one import methods

OPTION = "inquiry.repair"
STAGE = "late-2"  # late-1 is the revision after a sign in the run from the ordinary start (machine.Machine._late)
HANDED = ("g01", "g02")  # how the Actor is handed the failing runs: neutral names, as a trial's (d01) and the ordinary run's (e01)
TURNS = 1  # revision turns one round's evidence may take, whatever is left of the registered three
CONFIRMED = 2  # failing starts the Host runs once more, in the order the round found them
FAILURE = "curation_failure"
OPPORTUNITY = "repair_opportunity"
ATTRIBUTIONS = ("original_program", "candidate_only", "undetermined", "control", "none")
CONTROL_SETS = ("disabled", "reliance")
CANDIDATE_SETS = ("working", "confirmation", "regression", "try", "sweep", "inquiry")
FILE = "repairs.json"
WHY = ("allowance_exhausted", "not_reproduced", "no_episode_to_confirm", "not_handed", "earlier_task", "not_attempted_by_option", "no_revision", "revision_not_taken",
       "not_repaired_by_the_revision_taken")


def value(campaign: Any) -> str:
    return str(methods.value(campaign, OPTION))


def _state(log: Any) -> Any:
    if hasattr(log, "state"):
        return log.state()
    from friday_one.events import fold

    return fold(log)


def _start_word(start: Mapping[str, Any] | None) -> str:
    """A start as the store names it (``curation.adapter.start_key``), from the machine's ``{task, seed, scene}``."""
    start = start or {}
    scene = start.get("scene")
    return f"{start.get('task')}/case:{scene[0]}:{scene[1]}" if scene else f"{start.get('task')}/seed{start.get('seed')}"


# ---------------------------------------------------------------------------------------------- whose a failure is
def attribution(*, original: Mapping[str, Any] | None, candidate: Mapping[str, Any] | None = None, control: bool = False) -> str:
    """One start, read once: ``original`` / ``candidate``: ``{"valid", "signs"}`` of the newest valid run of the task's own frozen
    program, and of a copy that uses a draft, from it (None: no run). ``control``: the run had an entry disabled.

    The original's own sign is the original's whatever the copy did there: a difference between the two is then not the
    candidate's doing (0.60.0, ``cycle_five.attribution``). A candidate's failure counts against the candidate only where the
    original is known to have gone well from the same start under the same change."""
    if control:
        return "control"
    if original is not None and original.get("valid") and original.get("signs"):
        return "original_program"
    if candidate is not None and candidate.get("valid") and candidate.get("signs"):
        return "candidate_only" if original is not None and original.get("valid") else "undetermined"
    return "none"


# ---------------------------------------------------------------------------------------------- the one allowance
def allowance(campaign: Any, log: Any) -> dict[str, Any]:
    """The revisions after the freeze of one task, counted together: ``{"total", "used_by": {counterexamples, ordinary,
    curation}, "left"}``. ``total``: the registered ``budgets.challenge.revisions`` + ``late_revisions``. Used: every challenge
    revision turn the stage took (made or not: each used its number), the late revision when the ordinary run was handed, and
    every turn of this module's stage."""
    budgets = campaign.budgets["challenge"]
    total = int(budgets["revisions"]) + int(budgets.get("late_revisions") or 0)
    state = _state(log)
    done = [sid for sid, _outputs in state.done_with("")]
    used = {"counterexamples": sum(1 for sid in done if re.fullmatch(r".+:revision:\d+", sid)),
            "ordinary": 1 if (state.outputs("machine:late:found") or {}).get("goes_to_the_actor") else 0,
            "curation": sum(1 for sid in done if re.fullmatch(r"late-\d+:handed", sid) and sid != "late-1:handed")}
    return {"total": total, "used_by": used, "left": max(0, total - sum(used.values()))}


def revisions_limit(campaign: Any, kind: str, episodes: Any) -> int:
    """The machine's guard on the Host's retests (``HostEpisodes.formal``): how many revisions of ``kind`` may be retested. 1.0's
    two numbers, except under ``leftover``, where the late kind holds what the challenge left of the registered total."""
    budgets = campaign.budgets["challenge"]
    if kind == "challenge" or value(campaign) != "leftover":
        return int(budgets["revisions" if kind == "challenge" else "late_revisions"])
    return int(budgets["revisions"]) + int(budgets.get("late_revisions") or 0) - len({o["bundle_hash"] for o in episodes.retests("challenge")})


# ---------------------------------------------------------------------------------------------- reading the round's runs
def _signs(outputs: Mapping[str, Any]) -> list[str]:
    from friday_one.machine import Machine

    return Machine._signs(outputs)


def _store_of(tc: Any) -> Any:
    if getattr(tc, "store", None) is not None:
        return tc.store
    from friday_one.curation.store import Store

    return Store(tc.campaign.store_dir)


def _read(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default
    except ValueError:
        return default


def _write(path: Path, told: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f".{path.name}.tmp")
    part.write_text(json.dumps(told, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(part, path)


def _notes(tc: Any) -> Path:
    return Path(_store_of(tc).dir) / "curation"


def round_runs(tc: Any) -> list[dict[str, Any]]:
    """The formal runs of the task's curation round as its log holds them (``run:curator:curate:<n>``), oldest first."""
    return [outputs for _sid, outputs in tc.log.state().done_with("run:curator:curate:") if outputs.get("formal")]


def _sets(store: Any) -> dict[str, dict[str, Any]]:
    """Run -> the experiment that made it and the set it is of, from the store's experiments (a run of none: absent)."""
    found: dict[str, dict[str, Any]] = {}
    for told in store.experiments():
        for run in told.get("runs") or ():
            found[str(run.get("run"))] = {"experiment": told.get("id"), "kind": told.get("kind"), "set": run.get("set"), "entry": told.get("entry"), "version": told.get("version")}
    return found


def _kept_met(store: Any) -> dict[tuple[str, str, str], bool]:
    """``(task, bundle, start word)`` -> whether the gate holds that original as having met from there (``gate/originals.json``:
    a reading an earlier round made is used again and not run again, so this round's log has no run of it)."""
    found: dict[tuple[str, str, str], bool] = {}
    for key, readings in _read(Path(store.dir) / "gate" / "originals.json", {}).items():
        parts = str(key).split("|")
        for word, told in (readings or {}).items():
            if len(parts) >= 2 and (told or {}).get("met") is not None:
                found[(parts[0], parts[1], str(word))] = bool(told["met"])
    return found


def find(tc: Any, final: Mapping[str, Any] | None, *, finals: Mapping[str, Mapping[str, Any]] | None = None, sets: Mapping[str, Mapping[str, Any]] | None = None,
         kept: Mapping[tuple[str, str, str], bool] | None = None, signs_of: Any = None) -> dict[str, Any]:
    """What the runs of the round show, a start at a time: ``{"program", "found": [{task, start, word, attribution, signs, runs,
    clean_runs, program, experiment, entry, version, set}]}``. Only starts with something to tell: a valid run with a sign of an
    original (this task's, or an earlier task's as the store names it), or a valid run of a candidate that did not meet.

    ``finals``: task -> the final frozen program on record (default: the store's ``finals.json``); ``sets``: :func:`_sets`."""
    from friday_one.machine import bundle_hash_of

    read = signs_of or _signs
    store = _store_of(tc) if finals is None or sets is None or kept is None else None
    finals = dict(finals if finals is not None else _read(Path(store.dir) / "curation" / "finals.json", {}))
    sets = dict(sets if sets is not None else _sets(store))
    kept = dict(kept if kept is not None else _kept_met(store))
    mine = bundle_hash_of(final)
    originals = {str((told or {}).get("bundle_hash")): task for task, told in finals.items() if (told or {}).get("bundle_hash")}
    if mine is not None:
        originals[mine] = tc.task
    by_start: dict[tuple[str, str], dict[str, list[dict[str, Any]]]] = {}
    for outputs in round_runs(tc):
        start = outputs.get("start") or {}
        name = str((outputs.get("run") or {}).get("name"))
        told = sets.get(name) or {}
        role = "control" if told.get("set") in CONTROL_SETS else "original" if originals.get(str(outputs.get("bundle_hash"))) == start.get("task") else "candidate"
        by_start.setdefault((str(start.get("task")), json.dumps(start, sort_keys=True)), {}).setdefault(role, []).append({**outputs, "_set": told})
    found: list[dict[str, Any]] = []
    for (task, key), roles in by_start.items():
        start = json.loads(key)
        original = [{"run": o["run"]["name"], "valid": True, "signs": read(o), "outputs": o} for o in roles.get("original", ()) if o.get("valid")]
        failing = [item for item in original if item["signs"]]
        newest = original[-1] if original else None
        base = {"task": task, "start": start, "word": _start_word(start)}
        if failing:
            signs = list(dict.fromkeys(sign for item in failing for sign in item["signs"]))
            found.append({**base, "attribution": attribution(original=failing[-1]), "signs": signs, "runs": [item["run"] for item in failing],
                          "clean_runs": [item["run"] for item in original if not item["signs"]], "program": failing[-1]["outputs"].get("bundle_hash"),
                          "own": task == tc.task and failing[-1]["outputs"].get("bundle_hash") == mine})
        on_file = kept.get((task, str((finals.get(task) or {}).get("bundle_hash") if task != tc.task else mine), _start_word(start)))
        if newest is None and on_file is not None:  # the gate's reading on file: met, or not met (a sign of its own is not kept there)
            newest = {"signs": [] if on_file else ["task_not_met"]}
        copies: dict[str, list[dict[str, Any]]] = {}
        for o in roles.get("candidate", ()):
            if o.get("valid") and o.get("met") is False:  # one finding a copy and start, whatever the number of its runs that did not meet
                copies.setdefault(str(o.get("bundle_hash")), []).append(o)
        for program, runs in copies.items():
            told, signs = runs[0]["_set"], list(dict.fromkeys(sign for o in runs for sign in read(o)))
            found.append({**base, "attribution": attribution(original=None if newest is None else {"valid": True, "signs": newest["signs"]},
                                                           candidate={"valid": True, "signs": signs or ["task_not_met"]}),
                          "signs": signs, "runs": [o["run"]["name"] for o in runs], "program": program, "experiment": told.get("experiment"), "entry": told.get("entry"),
                          "version": told.get("version"), "set": told.get("set"), "own": False})
    return {"program": mine, "found": found}


def gate_runs(tc: Any) -> list[tuple[dict[str, Any], str]]:
    """The starts of the round's runs from which the task's frozen program (as the challenge left it) has a valid run that met and
    shows no sign, each with that run: required starts of a revision made on curation evidence. Empty unless the option is
    ``leftover`` (the machine's guard asks at every retest)."""
    if value(tc.campaign) != "leftover":
        return []
    mine = (tc.log.state().outputs("machine:challenge") or {}).get("bundle_hash")
    if mine is None:
        return []
    found: list[tuple[dict[str, Any], str]] = []
    for outputs in round_runs(tc):
        start = outputs.get("start") or {}
        if outputs.get("valid") and outputs.get("met") and outputs.get("bundle_hash") == mine and start.get("task") == tc.task \
                and start not in [known for known, _run in found] and not _signs(outputs):
            found.append((start, str(outputs["run"]["name"])))
    return found


def gate_starts(tc: Any) -> list[dict[str, Any]]:
    """The starts of :func:`gate_runs`, as the machine's guard holds a start (``HostEpisodes.held``)."""
    return [start for start, _run in gate_runs(tc)]


# ---------------------------------------------------------------------------------------------- the records
def _event_once(log: Any, kind: str, key: str, **fields: Any) -> None:
    if not any(event.get("kind") == kind and event.get("key") == key for event in log.read()):
        log.append(kind, key=key, **fields)


def _opportunity(tc: Any, item: Mapping[str, Any], status: str, why: str | None, account: Mapping[str, Any], **more: Any) -> dict[str, Any]:
    told = {"task": item["task"], "start": item["start"], "word": item["word"], "program": item.get("program"), "signs": list(item.get("signs") or ()),
            "evidence": list(item.get("runs") or ()), "status": status, "why": why, "found_in": tc.task, "allowance": dict(account), **more}
    _event_once(tc.log, OPPORTUNITY, f"{item['word']}|{item.get('program')}", **told)
    return told


def _keep(tc: Any, opportunities: Sequence[Mapping[str, Any]]) -> None:
    """``<store>/curation/repairs.json``: task -> its opportunities, one a start and program (the newest reading stays)."""
    if not opportunities:
        return
    path = _notes(tc) / FILE
    kept = _read(path, {})
    for told in opportunities:
        rows = [row for row in kept.get(told["task"], []) if (row.get("word"), row.get("program")) != (told["word"], told["program"])]
        kept[told["task"]] = [*rows, dict(told)]
    _write(path, kept)


def outstanding(store_or_campaign: Any, task: str | None = None) -> list[dict[str, Any]]:
    """The repair opportunities on file that nobody closed, oldest first (``[{task, start, word, program, signs, evidence, status,
    why, found_in}]``): for a later round, the version history and the report. Read-only."""
    directory = getattr(store_or_campaign, "dir", None) if not hasattr(store_or_campaign, "store_dir") else store_or_campaign.store_dir
    kept = _read(Path(str(directory)) / "curation" / FILE, {})
    return [row for name, rows in kept.items() if task is None or name == task for row in rows if row.get("status") == "outstanding"]


def close(store: Any, task: str, word: str, *, by: str, runs: Sequence[str] = ()) -> bool:
    """An outstanding opportunity of ``task`` at the start ``word`` is closed by ``by`` (a version the task adopted since, T's id),
    on the evidence of ``runs``. Appends to the row; False when none is outstanding there."""
    path = Path(str(store.dir)) / "curation" / FILE
    kept = _read(path, {})
    hit = False
    for row in kept.get(task, []):
        if row.get("word") == word and row.get("status") == "outstanding":
            row.update(status="closed", closed_by=str(by), closed_on=list(runs))
            hit = True
    if hit:
        _write(path, kept)
    return hit


def history(log: Any) -> list[dict[str, Any]]:
    """Every revision after the freeze that the machine itself took or did not take, in order: ``{stage, source, parent, bundle,
    taken, evidence, retests}`` (``machine:late``: the ordinary start; ``machine:repair``: curation). For the version history."""
    from friday_one.machine import bundle_hash_of

    state = _state(log)
    told: list[dict[str, Any]] = []
    for sid, stage, source in (("machine:late", "late-1", "ordinary"), ("machine:repair", STAGE, "curation")):
        outputs = state.outputs(sid) or {}
        if outputs.get("revision") is None:
            continue
        told.append({"stage": stage, "source": source, "parent": outputs.get("parent_hash"), "bundle": bundle_hash_of(outputs.get("revision")), "taken": bool(outputs.get("taken")),
                     "evidence": outputs.get("evidence") or ([outputs["counterexample"]] if outputs.get("counterexample") else []),
                     "retests": [test.get("run") for test in outputs.get("retests") or ()]})
    return told


def account(logs: Sequence[Any]) -> dict[str, Any]:
    """Over the logs of a campaign's tasks: what the rounds found and what became of it (host-only; for the report)."""
    found: dict[str, int] = {}
    status: dict[str, int] = {}
    why: dict[str, int] = {}
    turns = taken = 0
    for log in logs:
        events = log.read() if hasattr(log, "read") else list(log)
        for event in events:
            if event.get("kind") == FAILURE:
                found[str(event.get("attribution"))] = found.get(str(event.get("attribution")), 0) + 1
            elif event.get("kind") == OPPORTUNITY:
                status[str(event.get("status"))] = status.get(str(event.get("status")), 0) + 1
                if event.get("why"):
                    why[str(event["why"])] = why.get(str(event["why"]), 0) + 1
        outputs = _state(events).outputs("machine:repair") or {}
        turns += 1 if outputs.get("handed") else 0
        taken += 1 if outputs.get("taken") else 0
    return {"found_by_attribution": found, "opportunities": status, "outstanding_by_reason": why, "actor_turns": turns, "revisions_taken": taken}


# ---------------------------------------------------------------------------------------------- the stage
def _confirm(tc: Any, final: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """The frozen program once more from a failing start, recorded whole: an episode of the round (the Curator's ``again``, so a
    run of its own, given back to the step that asked after a kill), one more when it is not valid. ``{"runs", "valid",
    "signs", "outputs"}``; ``refused``: the round had no episode left."""
    from friday_one import stage_challenge
    from friday_one.episodes import EpisodeRefused
    from friday_one.machine import PURPOSE

    from friday_one.inquiry import refuse_held_out

    start = item["start"]
    refuse_held_out(tc.campaign, start)
    made = stage_challenge.make_start(tc)(str(start["task"]), int(start["seed"]), None if not start.get("scene") else tuple(start["scene"]))
    episodes = tc.episodes.bind("curator", "curate")
    runs: list[str] = []
    for attempt in (1, 2):
        again = f"repair:confirm:{item['word']}:{attempt}"
        try:
            episodes.formal(dict(final), made, PURPOSE["frozen"], again=again)
        except EpisodeRefused as refused:
            return {"runs": runs, "valid": False, "signs": None, "refused": list(getattr(refused, "reasons", ()) or ())}
        outputs = next(o for o in round_runs(tc) if o.get("again") == again)
        runs.append(str(outputs["run"]["name"]))
        if outputs.get("valid"):
            return {"runs": runs, "valid": True, "signs": _signs(outputs), "outputs": outputs}
    return {"runs": runs, "valid": False, "signs": None}


def _retest(tc: Any, host: Any, sid: str, bundle: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """One start of the revision's retest set. A start with a scene, and the registered start, are retested by the challenge
    stage's own function (``stage_challenge._retest_run``: its run, its one repeat, its reading of the change by
    ``friday_one.retested``). A start without a scene and other than the registered one (the ordinary start, a start of the
    gate's) is run as a check of the frozen revision, as the ordinary run and the gate's are: the episodes plan a development
    episode only from a session's own start, a registered case or a start its Actor was handed a record of."""
    from friday_one import retested, stage_challenge, tools_proposer
    from friday_one.episodes import EpisodeRefused
    from friday_one.inquiry import host_error, refuse_held_out
    from friday_one.machine import PURPOSE
    from friday_one.task import TaskStop

    scene = None if item["cases"] == "start" else (str(item["cases"]), str(item["case"]))
    seed = int(item["seed"]) if item.get("seed") is not None else int(item["case"])
    refuse_held_out(tc.campaign, {"seed": seed})
    more = {"word": _start_word({"task": tc.task, "seed": seed, "scene": scene}), "scene": None if scene is None else list(scene)}
    if scene is not None or seed == int(tc.campaign.seeds["first"]):
        told = stage_challenge._retest_run(tc, host, sid, bundle, item)
        failed = told.get("change") in (retested.DID_NOT_COME, *retested.BY_ITS_FAILURE) and told.get("host_dir")  # the Host's own failure to make it is no avoidance
        return {**told, **more, "change_error": host_error(SimpleNamespace(host_dir=told["host_dir"])) if failed else None}
    start = stage_challenge.make_start(tc)(tc.task, seed, None)
    invalid: list[str] = []
    base = {"handed": item["handed"], "cases": item["cases"], "case": item["case"], "seed": seed, "failed_before": bool(item.get("failed")), "before": item.get("before"), **more,
            **{key: True for key in ("owed", "unread") if item.get(key)}, "change": retested.NOT_ASKED, "change_error": None}
    for attempt in (1, 2):
        try:
            told = tools_proposer.formal_episode(host, f"{sid}:run:{attempt}", bundle, start, PURPOSE["frozen"], task=tc.task, seed=seed, case=None,
                                                 program=stage_challenge.identity(bundle))
        except EpisodeRefused as error:
            raise TaskStop(f"the Host's episodes refused a retest run of a revision made on curation evidence ({sid}): {list(error.reasons)}") from None
        if told["valid"]:
            signs, _rows = tools_proposer.signs_of(told)
            return {**told, **base, "signs": signs, "invalid_runs": invalid, "change_made": None}
        invalid.append(told["run"])
    return {"run": invalid[-1], "valid": False, **base, "signs": None, "invalid_runs": invalid}


def counts_of(test: Mapping[str, Any], *, strict: bool, void: bool) -> str | None:
    """What one retest of a revision is evidence of, for the revision or against it (None: neither): the framework's one answer per run
    (:func:`friday_one.retested.counts`) under its two terms, the options ``proposer.change_rule`` ``must_come`` (``strict``) and
    ``proposer.not_as_asked`` ``void``. A failing start is repaired by a retest that counts for the revision taken."""
    from friday_one import retested

    return retested.counts(valid=test["valid"], signs=test["signs"], change=str(test.get("change") or retested.NOT_ASKED), strict=strict, void=void)


def shown_from(retests: Sequence[Mapping[str, Any]], *, void: bool) -> list[Mapping[str, Any]]:
    """The retests a revision is shown from, which a later version of the task owes: those that count for it by the rule of 1.0 for the
    change (:func:`counts_of`, not strict), so that the same starts are owed under every ``proposer.change_rule``, as the challenge's
    protected starts are (``stage_challenge.protected_starts``). Under ``void`` a run whose change came and was not as asked shows nothing."""
    from friday_one import retested

    return [test for test in retests if counts_of(test, strict=False, void=void) == retested.FOR]


def _plain(item: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in item.items() if key != "outputs"}


FOLLOWED = "curate:host:follow"  # the step by which the store follows a revision taken (``stage_curate.Round.follow``)


def _followed(tc: Any, parent: Any, told: Mapping[str, Any]) -> Any:
    """The program the task settles with, the store made to follow it when it is a revision taken here: the round's own step that writes
    the store (:data:`FOLLOWED`), made once, put back and made again when a kill found it unfinished, and also made when the kill came
    between the decision and it. Nothing is called when no revision was taken."""
    if told.get("taken") and told.get("revision") is not None:
        from friday_one import stage_curate

        round_ = stage_curate.Round(tc, parent)  # as the round was made: its setup is on record, and nothing of it is done again
        round_.setup()
        round_.follow(told["bundle"])
    return told["bundle"]


def after_curation(machine: Any, tc: Any, final: Any) -> Any:
    """The program the task settles with. ``none`` (1.0), or a task without a frozen program: ``final``, and nothing is written.

    Steps of the task's log, each made once and found again after a kill: ``machine:repair:found`` (what the round's runs
    show, with ``curation_failure`` events), ``machine:repair:confirmed`` (the confirming runs), the Actor's turn in
    :data:`STAGE`, ``machine:late-2:protected``, ``machine:late-2:retest:<j>``, ``machine:repair`` (the decision, with
    ``late_revision_tested`` and a ``repair_opportunity`` for every failing start) and, after a revision taken, :data:`FOLLOWED`
    (the store follows the task's official program)."""
    option = value(tc.campaign)
    if option == "none" or final is None:
        return final
    from friday_agent import cycle_five
    from friday_one import stage_challenge
    from friday_one.episodes import Run
    from friday_one import retested
    from friday_one.inquiry import retest_reading
    from friday_one.machine import LATE_TESTED, VerdictRef, bundle_hash_of, jsonable, met_of
    from friday_one.task import TurnsUsed

    done = tc.log.state().outputs("machine:repair")
    if done is not None:
        return _followed(tc, final, done)
    log, once = tc.log, machine._once

    def found_effect() -> dict[str, Any]:
        told = find(tc, final)
        for item in told["found"]:
            _event_once(log, FAILURE, f"{item['word']}|{item.get('program')}|{item['attribution']}|{(item.get('runs') or [''])[0]}", task=item["task"], start=item["start"],
                        runs=item["runs"], program=item.get("program"), signs=item["signs"], attribution=item["attribution"], experiment=item.get("experiment"),
                        entry=item.get("entry"), version=item.get("version"), set=item.get("set"), found_in=tc.task,
                        what="a run of the curation round, read by the registered signs: whose failure it is, before anything is done about it")
        # The allowance as it stood when the round's runs were read: what is decided on it is decided once, also after a kill
        # in the turn it allows (whose own steps would otherwise count against it at the next start).
        return {**told, "allowance": allowance(tc.campaign, log)}

    step = once(log, "machine:repair:found", found_effect)
    found, counted = step["found"], step["allowance"]
    own = [item for item in found if item["attribution"] == "original_program" and item.get("own")]
    earlier = [item for item in found if item["attribution"] == "original_program" and not item.get("own")]
    may = option == "leftover" and counted["left"] >= 1 and counted["used_by"]["curation"] < TURNS

    def nothing(why: str | None, opportunities: Sequence[Mapping[str, Any]], **more: Any) -> dict[str, Any]:
        _keep(tc, opportunities)
        return {"bundle": jsonable(final), "parent": jsonable(final), "parent_hash": bundle_hash_of(final), "revision": None, "taken": False, "handed": None, "why": why,
                "found": len(found), "own": len(own), "opportunities": [dict(told) for told in opportunities], "allowance": counted, **more}

    def unattempted(why: str) -> list[dict[str, Any]]:
        return [_opportunity(tc, item, "outstanding", why, counted, attempted=False) for item in own] + \
               [_opportunity(tc, item, "outstanding", "earlier_task", counted, attempted=False) for item in earlier]

    if not own:
        return once(log, "machine:repair", lambda: nothing(None if not found else "no failure of this task's own frozen program", unattempted("")))["bundle"]
    if not may:
        why = "not_attempted_by_option" if option != "leftover" else "allowance_exhausted"
        return once(log, "machine:repair", lambda: nothing(why, unattempted(why)))["bundle"]

    # ---- shown again, recorded whole, before it costs a session
    def confirm_effect() -> dict[str, Any]:
        told = []
        for item in own[:CONFIRMED]:
            again = _confirm(tc, final, item)
            told.append({"word": item["word"], "runs": again["runs"], "valid": again["valid"], "signs": again["signs"], "refused": again.get("refused"),
                         "reproduced": bool(again["valid"] and again["signs"]), "run": _plain(again["outputs"]) if again.get("outputs") else None})
        return {"confirmed": told}

    confirmed = {told["word"]: told for told in once(log, "machine:repair:confirmed", confirm_effect)["confirmed"]}
    shown = [item for item in own if (confirmed.get(item["word"]) or {}).get("reproduced")]

    def reason(item: Mapping[str, Any]) -> str:
        told = confirmed.get(item["word"])
        return "not_handed" if told is None else "no_episode_to_confirm" if told.get("refused") or not told.get("valid") else "not_reproduced"

    if not shown:
        return once(log, "machine:repair", lambda: nothing("no failure of the original showed again", [
            *(_opportunity(tc, item, "outstanding", reason(item), counted, attempted=False, confirming=(confirmed.get(item["word"]) or {}).get("runs")) for item in own),
            *(_opportunity(tc, item, "outstanding", "earlier_task", counted, attempted=False) for item in earlier)]))["bundle"]

    # ---- the Actor's one turn: the failing runs under neutral names, with their registered verdicts
    handed: list[tuple[Any, Any, dict[str, Any]]] = []
    for name, item in zip(HANDED, shown, strict=False):
        outputs = confirmed[item["word"]]["run"]
        start = item["start"]
        made = stage_challenge.make_start(tc)(str(start["task"]), int(start["seed"]), None if not start.get("scene") else tuple(start["scene"]))
        run = Run(name=name, directory=Path(outputs["run"]["directory"]), host_dir=Path(outputs["run"]["host_dir"] or "/nonexistent"), purpose=outputs["run"].get("purpose") or "",
                  start=made, valid=True, summary=None)
        handed.append((run, VerdictRef(True, outputs["verdict"].get("completed"), dict(outputs["verdict"]["principles"])), item))
    turn = machine.ports.stages.get("repair")
    if turn is None:
        from friday_one import stage_develop

        def turn(tc: Any, k: int, run: Any, verdict: Any, **more: Any) -> Mapping[str, Any]:
            return stage_develop.run_challenge_turn(tc, k, run, verdict, stage=STAGE, **more)

    machine._boundary()
    try:
        revised = dict(turn(tc, 2, handed[0][0], handed[0][1], **({"others": [(run, verdict) for run, verdict, _item in handed[1:]]} if handed[1:] else {})) or {})
    except TurnsUsed:  # the Actor's turns or the stage's tokens are used: no revision, the earlier program stands
        revised = {"outcome": "stopped", "bundle": None, "ended_by": "turns_used"}
    revision = revised.get("bundle") if bundle_hash_of(revised.get("bundle")) is not None else None
    retests: list[dict[str, Any]] = []
    protected: list[dict[str, Any]] = []
    # What each retest counts as, for the revision or against it, is the framework's one answer per run (``retested.counts``) under the campaign's
    # two terms; the challenge stage's own function marks the retests by it, as it marks those of its own revisions.
    strict, void = stage_challenge.must_come(tc), stage_challenge.voids(tc)
    failed_keys = [("start" if not item["start"].get("scene") else str(item["start"]["scene"][0]),
                    str(item["start"]["seed"]) if not item["start"].get("scene") else str(item["start"]["scene"][1])) for _run, _verdict, item in handed]
    owed: set[tuple[str, str]] = set(failed_keys)
    if revision is not None:
        given = (log.state().outputs("machine:late") or {}).get("bundle") or final
        # The failures the revision has to repair (``owed`` of ``stage_challenge.decision``): the failing starts it was handed and, under a term by
        # which a retest can be left untested, those the program in force leaves on record, as the stage counts them for its own revisions.
        owed = {*failed_keys, *(stage_challenge.to_repair(tc, given) if strict or void else ())}
        runs = list(stage_challenge.runs_of_version(tc, stage_challenge.plain_bundle(final), given))
        for start, name in gate_runs(tc):  # the gate's starts the program met from: required of its revision as the registered start is
            if not start.get("scene"):
                seed = int(start["seed"])
                runs.append({"run": name, "handed": f"start-{seed}", "cases": "start", "case": str(seed), "signs": [], "seed": seed})
        for (cases, case), (_run, _verdict, item) in zip(failed_keys, handed, strict=True):
            runs.append({"run": confirmed[item["word"]]["runs"][-1], "handed": f"start-{case}" if cases == "start" else case, "cases": cases, "case": case,
                         "signs": list(confirmed[item["word"]]["signs"]), "seed": int(item["start"]["seed"])})
        known = {(str(item["cases"]), str(item["case"])): item for item in runs}
        host = stage_challenge.retest_context(tc, STAGE)
        protected = once(log, f"machine:{STAGE}:protected", lambda: stage_challenge.protect(tc, given))["starts"]
        for j, item in enumerate(stage_challenge.with_protected(cycle_five.retest_of(runs), protected), 1):
            machine._boundary()
            retests.append(_retest(tc, host, f"machine:{STAGE}:retest:{j}", revision, {**known.get((str(item["cases"]), str(item["case"])), {}), **item}))

    retests = stage_challenge.marked(retests, strict=strict, void=void)

    def counts_as(test: Mapping[str, Any]) -> str | None:
        return counts_of(test, strict=strict, void=void)

    def effect() -> dict[str, Any]:
        # Whether the revision is taken is decided by the one function that decides it for every revision (``stage_challenge.decision``).
        decided = stage_challenge.decision(retests, owed=owed, failed=failed_keys if stage_challenge.no_loss(tc) else None,
                                           minimum=str(methods.value(tc.campaign, "proposer.retest_minimum")))
        still, lost = decided["still"], decided["lost"]
        taken = revision is not None and bool(decided["passed"])
        # What each retest shows, in the words of ``friday_one.retested`` and by its function (``inquiry.retest_reading``).
        readings = [{"start": test["handed"], "run": test["run"], "change": test.get("change") or retested.NOT_ASKED, "counts": counts_as(test),
                     "reading": retest_reading(valid=test["valid"], signs=test["signs"], change=str(test.get("change") or retested.NOT_ASKED), error=test.get("change_error"))}
                    for test in retests]
        if revision is not None:
            failed = stage_challenge.protected_failed(retests, protected)
            _event_once(log, LATE_TESTED, STAGE, task=tc.task, revision=bundle_hash_of(revision), parent=bundle_hash_of(final), taken=taken, source="curation",
                        starts=[{"start": test["handed"], "failed_before": test["failed_before"], "before": test.get("before"), "after": test["run"], "valid": test["valid"],
                                 "signs_after": test["signs"], "met": met_of(test) if test.get("valid") else None} for test in retests],
                        still_shows_a_sign_from=still, lost_a_start_the_version_before_met_from=lost, evidence=[test["run"] for test in retests], protected_failed=failed,
                        readings=readings, retests_that_tested=retested.tests_of(retests),
                        what="a revision made on a failure of the frozen program that a run of its curation round found and a second run showed again: run from "
                             "the failing start, from every start the version before it had met from (the gate's among them) and from every protected start; "
                             "both versions stay on record")
            stage_challenge.protected_reads(tc, f"machine:{STAGE}", STAGE, None, revision, retests, protected)
        gained = {test["handed"] for test in retests if counts_as(test) == retested.FOR}  # a failing start is repaired by a retest that counts for the revision
        opportunities = []
        for item in own:
            was = next(((cases, case) for (cases, case), (_run, _verdict, other) in zip(failed_keys, handed, strict=True) if other is item), None)
            if was is None:
                opportunities.append(_opportunity(tc, item, "outstanding", reason(item), counted, attempted=False))
            elif taken and (f"start-{was[1]}" if was[0] == "start" else was[1]) in gained:
                opportunities.append(_opportunity(tc, item, "repaired", None, counted, attempted=True, by=bundle_hash_of(revision)))
            else:
                why = "no_revision" if revision is None else "revision_not_taken" if not taken else "not_repaired_by_the_revision_taken"
                opportunities.append(_opportunity(tc, item, "outstanding", why, counted, attempted=True, still_shows_a_sign_from=still, lost=lost, ended_by=revised.get("ended_by")))
        opportunities += [_opportunity(tc, item, "outstanding", "earlier_task", counted, attempted=False) for item in earlier]
        _keep(tc, opportunities)
        kinds = {(str(start["cases"]), str(start["case"])): start["start_kind"] for start in protected}
        # The task's answer is the program returned here. When it is the revision, the store is made to follow it in a step of its own
        # (``_followed``: ``store_follows``); the round's readings stay those of the program the round read (the parent).
        # ``parent`` and ``bundle`` are bundles (``{session_dir, label, bundle_hash}``), as the version history reads them (``transfer.own``).
        return {"bundle": jsonable(revision if taken else final), "parent": jsonable(final), "parent_hash": bundle_hash_of(final), "revision": jsonable(revision),
                "taken": taken, "store_follows": taken,
                "handed": [run.name for run, _verdict, _item in handed], "evidence": [confirmed[item["word"]]["runs"][-1] for _run, _verdict, item in handed],
                "ended_by": revised.get("ended_by"), "why": None if taken else ("no_revision" if revision is None else "revision_not_taken"),
                "retests": [{key: test.get(key) for key in ("handed", "run", "valid", "signs", "failed_before")} for test in retests], "readings": readings,
                "still_shows_a_sign_from": still, "lost": lost, "found": len(found), "own": len(own), "opportunities": [dict(told) for told in opportunities],
                "allowance": allowance(tc.campaign, log),
                # What a later version of this task owes (the version history's required starts): every start the revision is shown from, as the
                # store names a start, with what it was required for. Shown from: its retest there counts for it by the rule of 1.0 for the change,
                # so that the same starts are owed under every ``proposer.change_rule``, as the challenge's protected starts are; ``counts`` is the
                # answer under the campaign's own two terms. Every retest, shown from or not, is in ``readings``.
                "required_starts": [{"start": test["word"], "seed": test["seed"], "scene": test["scene"], "asks_change": (test.get("change") or retested.NOT_ASKED) != retested.NOT_ASKED,
                                     "change": test.get("change") or retested.NOT_ASKED, "counts": counts_as(test),
                                     "kind": "failing" if test["failed_before"] else "protected" if key in kinds else "met_before", "protected": kinds.get(key),
                                     "handed": test["handed"], "run": test["run"]}
                                    for test in shown_from(retests, void=void) for key in [(str(test["cases"]), str(test["case"]))]]}

    return _followed(tc, final, once(log, "machine:repair", effect))


__all__ = ["ATTRIBUTIONS", "FAILURE", "OPPORTUNITY", "STAGE", "account", "after_curation", "allowance", "attribution", "close", "counts_of", "find", "gate_starts", "history",
           "outstanding", "revisions_limit", "shown_from", "value"]
