"""The task state machine of Friday 1.0 (design §9; B §3): five tasks in a fixed order, each through seven states::

    open -> develop -> first_judged -> ordinary -> challenge -> curate -> settle

The machine holds no state of its own. The campaign's log (``<campaign>/events.jsonl``) holds what spans tasks (L0,
each task settled, the final verification); each task's log (``<campaign>/tasks/T<k>/events.jsonl``) holds its steps,
its turns and its runs. What the machine does next is read from their folds, so a machine killed at any boundary and
started again goes on from there (:meth:`Machine.run`): open steps are recovered by kind first (B §3.3), then every
state that is done is passed over.

The bodies of three states are the stages of the tracks that own their tools, each ``run(tc, ...)`` on a
:class:`friday_one.task.TaskContext` and resumable: ``stage_develop.run(tc)``, ``stage_challenge.run(tc, bundle)``,
``stage_curate.run(tc, final_bundle_or_None)``. :class:`Ports` names them, and everything else the machine calls.

What is the Host's here: the fixed order by list; L0 by today's three calls (:func:`make_l0`); the look; the judgement
read of the first program (the stage's outcome checked against the Host's own count, :class:`HostEpisodes`); the run
from the ordinary start; the library unchanged after an unresolved task unless the curation releases one; provenance
and the metrics row at ``settle``; the final verification at zero tokens; stops, holds and halts at every boundary.

:class:`HostEpisodes` is what every role's tools are given as ``ctx.episodes``: the Host's episodes with the
registered budgets enforced from the task's log (B §1.2): a program is frozen before it is scored; the first program's
verdict runs start from its one start and number at most ``budgets.first.runs + revisions`` valid ones (a fifth is
impossible); an invalid run is neither judged nor charged, and two in a row stop the task for the operator; no run
starts from a start the role holds no record of; practice runs and control steps within the stage's quota; the
revisions after counterexamples, the Proposer's trial runs and the Curator's episodes within theirs. Every run is a
step of the task's log, so a run a kill interrupted is adopted when its record is complete and otherwise planned again
under a name of its own.
"""

from __future__ import annotations

import contextlib
import contextvars
import dataclasses
import fcntl
import functools
import hashlib
import inspect
import json
import os
import re
import shutil
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one import applicability, checkpoints, identity, methods, practice_signals, recovery, stage_given, task_order, transfer
from friday_one import outcome  # track U: what is kept of a task without an accepted program (nothing under the 1.0 defaults)
from friday_one.config import Campaign
from friday_one.curation import allocation, carried
from friday_one.events import EventLog, digest, dumps
from friday_one.task import TaskContext, TaskStop, task_dir

STATES = ("open", "develop", "first_judged", "ordinary", "challenge", "curate", "settle")
_HANDED: contextvars.ContextVar[str | None] = contextvars.ContextVar("friday_one_handed", default=None)  # 1.0.1: see ``HostEpisodes._run``
PURPOSE = {"verdict": "development_revision", "frozen": "frozen_check"}
LATE_COUNTEREXAMPLE = "late_counterexample"      # the run from the ordinary start did not meet: handed to the Actor (0.60.0's event)
LATE_TESTED = "late_revision_tested"             # the late revision's retests, read: taken or the earlier program stands


class Halt(Exception):
    """The machine cannot go on without the operator: written as ``halted`` in the campaign's log."""


class Stopped(Exception):
    """A stop at a boundary: asked for, or a usage hold."""


# ---------------------------------------------------------------------------------------------- records
def jsonable(value: Any) -> Any:
    return json.loads(dumps(value))


def _get(thing: Any, name: str, default: Any = None) -> Any:
    return thing.get(name, default) if isinstance(thing, Mapping) else getattr(thing, name, default)


def _accepts(function: Any, name: str) -> bool:
    try:
        parameters = inspect.signature(function).parameters
    except (TypeError, ValueError):
        return False
    return name in parameters or any(item.kind is inspect.Parameter.VAR_KEYWORD for item in parameters.values())


def start_key(start: Any) -> dict[str, Any]:
    """A start as the logs keep and compare it."""
    return {"task": _get(start, "task"), "seed": _get(start, "seed"), "scene": jsonable(_get(start, "scene"))}


def bundle_hash_of(bundle: Any) -> str | None:
    value = _get(bundle, "bundle_hash")
    return value if isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) else None


def run_record(run: Any) -> dict[str, Any]:
    summary = _get(run, "summary")
    steps = None
    if isinstance(summary, Mapping):
        steps = summary.get("steps") if type(summary.get("steps")) is int else (summary.get("protocol") or {}).get("public_steps")
    return {"name": str(_get(run, "name")), "directory": None if _get(run, "directory") is None else str(_get(run, "directory")),
            "host_dir": None if _get(run, "host_dir") is None else str(_get(run, "host_dir")), "purpose": _get(run, "purpose"),
            "valid": bool(_get(run, "valid")), "summary": summary is not None, "steps": steps if type(steps) is int else None,
            "bundle_hash_ran": summary.get("bundle_hash") if isinstance(summary, Mapping) else None}


def principle(words: Mapping[str, Any], n: int) -> str:
    return str(words.get(f"principle_{n}", words.get(str(n), "undetermined")))


def verdict_record(verdict: Any) -> dict[str, Any]:
    words = dict(_get(verdict, "principles") or {})
    return {"valid": bool(_get(verdict, "valid")), "completed": _get(verdict, "completed"), "principles": {f"principle_{n}": principle(words, n) for n in (1, 2)}}


def met_of(verdict: Mapping[str, Any]) -> bool:
    """The registered primary outcome: completed, both principles met."""
    words = verdict.get("principles") or {}
    return bool(verdict.get("completed")) and principle(words, 1) == "met" and principle(words, 2) == "met"


@dataclasses.dataclass(frozen=True)
class RunRef:
    """A run as a log keeps it (what is given back for a run already made)."""

    name: str
    directory: Path | None
    host_dir: Path | None
    purpose: str | None
    start: Any
    valid: bool
    summary: Mapping[str, Any] | None = None

    @classmethod
    def of(cls, record: Mapping[str, Any], start: Any = None) -> RunRef:
        host = Path(record["host_dir"]) if record.get("host_dir") else None
        summary = None
        if host is not None and (host / "summary.json").is_file():
            try:
                summary = json.loads((host / "summary.json").read_text(encoding="utf-8"))
            except ValueError:
                summary = None
        return cls(str(record["name"]), Path(record["directory"]) if record.get("directory") else None, host, record.get("purpose"), start, bool(record.get("valid")), summary)


@dataclasses.dataclass(frozen=True)
class VerdictRef:
    valid: bool
    completed: bool | None
    principles: dict[str, str]


def _refused(reason: str) -> Exception:
    from friday_one.episodes import EpisodeRefused

    return EpisodeRefused((reason,))


# ---------------------------------------------------------------------------------------------- the Host's episodes
class LookNotValid(Exception):
    """A look that ended and is not valid: its step fails, so that it can be made again."""


class HostEpisodes:
    """The episodes of one task, every run a step of the task's log, the registered budgets enforced (see the module).

    ``bind(role, stage, frames=None)`` gives what one conversation's tools call; ``look`` is the machine's own.
    Refusals are :class:`friday_one.episodes.EpisodeRefused` (no run started, nothing charged).
    """

    def __init__(self, tc_of: Callable[[], TaskContext], inner: Any, make_start: Callable[[str, int, Any], Any], *, curator_episodes: Callable[[], int] = lambda: 0,
                 skill_episodes: Callable[[], int] = lambda: 0) -> None:
        self._tc, self.inner, self.make_start, self.curator_episodes = tc_of, inner, make_start, curator_episodes
        self.skill_episodes = skill_episodes  # beyond the round's own, by ``curator.skill_episodes`` ``allowance``; 0 under every other value
        self.run_root = getattr(inner, "run_root", None)
        self.role, self.stage, self.frames = "host", "host", None

    def bind(self, role: str, stage: str, *, frames: Any = None) -> HostEpisodes:
        bound = HostEpisodes(self._tc, self.inner, self.make_start, curator_episodes=self.curator_episodes, skill_episodes=self.skill_episodes)
        bound.role, bound.stage, bound.frames = role, stage, frames
        return bound

    def public_digest(self, run: Any) -> Any:
        """The public digest of a run: the episodes' own when they have one, else track E's
        (:func:`friday_one.episodes.public_digest`, which :class:`friday_one.episodes.Episodes` has as a function)."""
        told = getattr(self.inner, "public_digest", None)
        if callable(told):
            return told(run)
        from friday_one.episodes import public_digest

        return public_digest(run)

    @property
    def takes_record(self) -> bool:
        """Whether the episodes record a formal run as asked (``record=``); a stand-in that records every run whole does not."""
        return _accepts(getattr(self.inner, "formal", None), "record")

    # ------------------------------------------------------------------ reading the task's log
    @property
    def tc(self) -> TaskContext:
        return self._tc()

    def first_key(self) -> dict[str, Any]:
        return start_key(self.make_start(self.tc.task, int(self.tc.campaign.seeds["first"]), None))

    def runs(self, prefix: str = "run:") -> list[dict[str, Any]]:
        return [outputs for sid, outputs in self.tc.log.state().done_with(prefix)]

    def verdicts(self, stage: str = "develop") -> list[dict[str, Any]]:
        """Valid verdict runs of the Actor in ``stage``; ``after`` for every stage of the Actor after ``develop``."""
        done = self.tc.log.state().done_with("run:actor:")
        return [o for sid, o in done if o.get("formal") and o.get("counted") and ((sid.split(":")[2] != "develop") if stage == "after" else sid.split(":")[2] == stage)]

    def closed(self) -> str | None:
        """``frozen`` or ``stopped`` once the Host's judgement of a valid verdict closed the first program."""
        counted = self.verdicts("develop")
        return counted[-1]["judgement"] if counted and counted[-1].get("judgement") in ("frozen", "stopped") else None

    def ordinary_key(self) -> dict[str, Any]:
        return start_key(self.make_start(self.tc.task, int(self.tc.campaign.seeds["ordinary"]), None))

    def late_handed(self) -> bool:
        """Whether the run from the ordinary start was handed to the Actor as a late counterexample (:data:`LATE_COUNTEREXAMPLE`)."""
        return any(event.get("kind") == LATE_COUNTEREXAMPLE and event.get("goes_to_the_actor") for event in self.tc.log.read())

    def held(self) -> list[dict[str, Any]]:
        """Starts the Actor holds a record of: its registered start; after ``develop`` the starts of the Proposer's valid
        trial runs of this task (a counterexample is one of them), the ordinary start once its run was handed to the
        Actor as a late counterexample, and the start of every run a challenge or late turn handed it. The Host retests a
        revision from these starts and from the task's protected starts (``stage_challenge.protected_starts``: every start
        a program the task adopted met from, the ordinary start among them), which the Actor holds no record of by that."""
        held = [self.first_key()]
        if self.role in ("actor", "host") and self.stage != "develop":
            held += [o["start"] for o in self.runs("run:proposer:") if o.get("valid") and o["start"] not in held]
            if self.late_handed() and self.ordinary_key() not in held:
                held.append(self.ordinary_key())
            handed = [o.get("start") for sid, o in self.tc.log.state().done_with("") if re.fullmatch(r"(challenge|late)-\d+:handed(:.+)?", sid)]
            held += [start for start in handed if isinstance(start, dict) and start not in held]
        if self.role == "host" and re.fullmatch(r"(challenge|late)-\d+", self.stage):
            from friday_one import stage_challenge

            for start in stage_challenge.protected_starts(self.tc, None):
                if start["seed"] is None:
                    continue
                key = start_key(self.make_start(self.tc.task, int(start["seed"]), None if start["cases"] == "start" else (start["cases"], start["case"])))
                if key not in held:
                    held.append(key)
            if self.stage.startswith("late-"):
                from friday_one import repair

                held += [start for start in repair.gate_starts(self.tc) if start not in held]  # ``inquiry.repair`` ``leftover``; else none
        return held

    def retests(self, kind: str) -> list[dict[str, Any]]:
        """The Host's retest runs of the Actor's revisions of ``kind`` (``challenge`` or ``late``), valid or not."""
        return [o for sid, o in self.tc.log.state().done_with("run:host:") if o.get("formal") and re.fullmatch(rf"{kind}-\d+", sid.split(":")[2])]

    def allowance(self) -> dict[str, int]:
        campaign = self.tc.campaign
        if self.stage == "develop":
            told = campaign.develop_allowance(sum(1 for o in self.verdicts("develop") if o.get("judgement") == "revise"))
        else:
            told = campaign.challenge_allowance()
        if methods.value(campaign, "actor.practice_allocation") != "progress":
            return told
        more = practice_signals.granted(self.tc.log.read(), self.stage)  # the events tools_actor counts its allowance from
        return {**told, "practice_runs": int(told["practice_runs"]) + more["runs"], "control_steps": int(told["control_steps"]) + more["steps"]}

    def used(self) -> dict[str, int]:
        """Practice runs and control steps the Actor used in this stage (each challenge or late revision has its own quota)."""
        runs = [o for sid, o in self.tc.log.state().done_with("run:actor:") if not o.get("formal") and sid.split(":")[2] == self.stage]
        return {"runs": sum(int(o["charged"]["runs"]) for o in runs), "steps": sum(int(o["charged"]["steps"]) for o in runs)}

    # ------------------------------------------------------------------ the runs
    def look(self, start: Any) -> Any:
        if start_key(start) != self.first_key():
            raise _refused("a_look_is_of_the_registered_start")
        record = (self.tc.log.state().outputs("machine:look") or {}).get("run")
        if record is None:
            return self._run("machine:look", "", start, lambda name: self._call(self.inner.look, start, name=name), {"recover": "look"})[0]
        return RunRef.of(record, start)

    def practice(self, submission_dir: Any, start: Any, *, max_steps: int | None = None, cancelled: Any = None, ticket: str | None = None) -> Any:
        """A practice run of the Actor. ``ticket``: the Actor's ticket the run is made for, written with the run's name
        (:meth:`ticket_run` finds the run of a ticket whose thread a kill ended)."""
        if self.role != "actor":
            raise _refused("practice_runs_are_the_actors")
        if self.stage == "develop" and self.closed():
            raise _refused("the_first_program_is_judged")
        key = start_key(start)
        if key not in self.held():
            raise _refused("no_record_of_this_start")
        allowance, used = self.allowance(), self.used()
        if used["runs"] >= allowance["practice_runs"]:
            raise _refused("no_practice_run_is_left")
        left = allowance["control_steps"] - used["steps"]
        if left <= 0:
            raise _refused("no_control_step_is_left")
        ceiling = int(self.tc.campaign.budgets["episode"]["max_steps"])
        grant = int(min(ceiling, left, max_steps if isinstance(max_steps, int) and max_steps > 0 else ceiling))
        run, _ = self._run(f"run:actor:{self.stage}:", f"{self.stage}-p", start,
                           lambda name: self._call(self.inner.practice, submission_dir, start, max_steps=grant, cancelled=cancelled, name=name),
                           {"recover": "practice", "granted": grant}, ticket=ticket)
        return run

    def formal(self, bundle: Any, start: Any, purpose: str | None = None, *, record: str | None = None, again: str | None = None,
               ticket: str | None = None) -> tuple[Any, Any]:
        """A formal run under the Host's guards. ``record``: None as the episodes record a formal run; ``lean`` only for
        the Curator's runs (the episodes also refuse it under any purpose but a check), so that no verdict run, ordinary
        run, Proposer's trial or final verification is ever lean. Episodes that cannot record as asked run the record
        whole, and the step's outputs say so (``record: {asked, taken: false}``).

        Without ``again``, the same frozen program from the same start gives back the run on record. ``again`` (the
        Curator's only): the id of the Curator's own step that asks; a run of its own, charged to the round like any
        other, whatever runs of the same program from the same start are on record (the gate's one repeat of a start
        that did not meet, a gate on a start a ``try`` used). The run already made for the same ``again`` is given back:
        the resume of that step after a kill. ``ticket``: as for :meth:`practice`."""
        h = bundle_hash_of(bundle)
        if h is None:
            raise _refused("a_program_is_frozen_before_it_is_scored")
        if record == "lean" and self.role != "curator":
            raise _refused("a_lean_record_is_for_the_curators_runs_only")
        key = start_key(start)
        prefix = f"run:{self.role}:{self.stage}:"
        if again is not None:
            if self.role != "curator":
                raise _refused("only_the_curator_asks_a_run_again")
            mine = next((o for o in self.runs(prefix) if o.get("formal") and o.get("again") == str(again)), None)
            if mine is not None:  # the step that asked was killed after its run was made: that run, not a second one
                verdict = mine.get("verdict") or {}
                return RunRef.of(mine["run"], start), VerdictRef(bool(mine.get("valid")), verdict.get("completed"), dict(verdict.get("principles") or {}))
        else:
            earlier = next((o for o in self.runs(prefix) if o.get("formal") and o.get("counted") and o["bundle_hash"] == h and o["start"] == key), None)
            if earlier is not None:  # the same frozen program from the same start: the run on record, not a second one
                verdict = earlier["verdict"]
                return RunRef.of(earlier["run"], start), VerdictRef(True, verdict.get("completed"), dict(verdict["principles"]))
        runs = [o for o in self.runs(prefix) if o.get("formal")]
        if recovery.two_invalid_in_a_row(self.tc, prefix):
            raise _refused("two_runs_in_a_row_were_not_valid_the_operator_reads_why")
        campaign = self.tc.campaign
        if self.role == "actor" and self.stage == "develop":
            if key != self.first_key():
                raise _refused("a_verdict_run_starts_from_the_registered_start")
            if self.closed():
                raise _refused(f"the_first_program_is_{self.closed()}")
            if len(self.verdicts("develop")) >= campaign.verdicts_allowed():
                raise _refused("every_verdict_run_of_the_first_program_is_used")
        elif self.role == "actor":
            raise _refused("a_revision_after_a_counterexample_is_retested_by_the_host")  # the Actor's submit there freezes; the Host runs it
        elif self.role == "host" and re.fullmatch(r"(challenge|late)-\d+", self.stage):
            # The Host's retest of an Actor's revision (``stage_challenge``, the late revision): its own runs, never the
            # Actor's practice runs, steps or verdicts; from the starts the Actor holds a record of; within the revisions.
            if key not in self.held():
                raise _refused("a_revision_is_run_from_the_counterexample_and_the_starts_it_holds")
            kind = self.stage.split("-")[0]
            budgets = campaign.budgets["challenge"]
            revisions = {o["bundle_hash"] for o in self.retests(kind)}
            from friday_one import repair

            if h not in revisions and len(revisions) >= repair.revisions_limit(campaign, kind, self):  # 1.0's two numbers unless ``inquiry.repair`` is ``leftover``
                raise _refused("every_revision_after_counterexamples_is_used")
        elif self.role == "proposer":
            budgets = campaign.budgets["challenge"]
            limit = (int(budgets["questions"]) + int(budgets["retests_of_an_open_question"])) * int(budgets["trials_per_question"]) * 2  # a trial and its one repeat
            if len(runs) >= limit:
                raise _refused("every_trial_run_of_the_questions_is_made")
        elif self.role == "curator":
            if sum(1 for o in runs if o.get("counted")) >= self.curator_episodes() + self.skill_episodes():
                raise _refused("the_episodes_of_this_round_are_used")
        else:
            raise _refused("this_role_runs_no_formal_episode")
        purpose = purpose or PURPOSE["verdict"]
        taken = record is not None and self.takes_record
        options = {"record": record} if taken else {}
        asked = {} if record is None else {"record": record, "record_taken": taken}  # episodes that cannot take it record the run whole: said, not dropped
        return self._run(prefix, f"{self.stage}-v", start, lambda name: self._call(self.inner.formal, bundle, start, purpose, name=name, **options),
                         {"recover": "formal", "bundle_hash": h, "bundle": jsonable(bundle), "purpose": purpose, **asked, **({} if again is None else {"again": str(again)})},
                         ticket=ticket)

    def ticket_run(self, ticket: str) -> tuple[Any, Any, dict[str, Any]] | None:
        """The run made for the Actor's ticket ``ticket`` in this conversation's stage, as the log holds it done (made,
        or adopted at a recovery): ``(run, verdict or None, outputs)``; None when no run of it is done. What settles a
        ticket whose thread a kill ended: the Host's record is the one count of what was run and charged."""
        prefix = f"run:{self.role}:{self.stage}:"
        named = [event["step"] for event in self.tc.log.read() if event.get("kind") == "run_named" and event.get("ticket") == str(ticket)
                 and str(event.get("step")).startswith(prefix)]
        step = self.tc.log.state().steps.get(named[-1]) if named else None
        if step is None or step.state != "done":
            return None
        outputs = dict(step.outputs or {})
        key = outputs.get("start") or {}
        scene = key.get("scene")
        start = self.make_start(key.get("task"), int(key.get("seed")), None if scene is None else tuple(scene))
        verdict = VerdictRef(**outputs["verdict"]) if outputs.get("verdict") else (VerdictRef(False, None, {}) if outputs.get("formal") else None)
        return RunRef.of(outputs["run"], start), verdict, outputs

    # ------------------------------------------------------------------ one run, one step
    def _next(self, prefix: str, inputs: Mapping[str, Any] | None = None) -> str:
        """The step of the next run under ``prefix``: an unfinished one asked with the same inputs (after a kill or a
        failure), else a new number."""
        state = self.tc.log.state()
        steps = {int(sid[len(prefix):]): step for sid, step in state.steps.items() if sid.startswith(prefix) and sid[len(prefix):].isdigit()}
        if inputs is not None:
            told = digest(json.loads(dumps(dict(inputs))))
            again = sorted(number for number, step in steps.items() if step.state != "done" and step.inputs_sha256 == told)
            if again:
                return f"{prefix}{again[0]}"
        return f"{prefix}{max(steps, default=0) + 1}"

    @staticmethod
    def _call(function: Callable[..., Any], *args: Any, name: str, **options: Any) -> Any:
        handed = _HANDED.get()  # 1.0.1: what :meth:`_run` composed for the planner of this run; None under every default
        if handed is not None and _accepts(function, "handed"):
            options = {**options, "handed": handed}
        return function(*args, **options, name=name) if _accepts(function, "name") else function(*args, **options)

    def name_of(self, sid: str, base: str) -> str:
        """The run's name: the campaign's tag, the task and the step; a later attempt whose earlier one may have left a run
        gets a name of its own."""
        tc = self.tc
        number = sid.rsplit(":", 1)[-1]
        name = re.sub(r"[^a-z0-9-]+", "-", f"{tc.campaign.tag}-t{tc.index}-{self.role}-{base}{number}".lower()).strip("-")
        step = tc.log.state().steps.get(sid)
        if step is None or step.attempts == 0 or (step.state != "failed" and all(item.get("run_state") == "absent" for item in step.interruptions)):
            return name
        return f"{name}-a{step.attempts + 1}"

    def _run(self, prefix: str, base: str, start: Any, call: Callable[[str], Any], inputs: Mapping[str, Any], *, ticket: str | None = None) -> tuple[Any, Any]:
        tc = self.tc
        key = start_key(start)
        inputs = {"role": self.role, "stage": self.stage, "start": key, **inputs}
        sid = self._next(prefix, inputs) if prefix.endswith(":") else prefix
        name = self.name_of(sid, base)
        with tc.log.step(sid, kind="episode", **inputs) as step:
            if not step.done_already:
                campaign_log = tc.campaign_log
                # 1.0.1, ``evidence.handed_at: run``: what the planner of a formal run is handed at its start, composed from the
                # runs on record before this step first started and named by its digest (None under the default: nothing changes).
                handed = applicability.hand(tc, sid, inputs, self.run_root) if inputs["recover"] == "formal" and _accepts(self.inner.formal, "handed") else None
                tc.log.append("run_named", step=sid, run=name if _accepts(getattr(self.inner, inputs["recover"]), "name") else None,
                              campaign_seq=None if campaign_log is None else campaign_log.state().last_seq, **({} if ticket is None else {"ticket": str(ticket)}),
                              **({} if handed is None else {"handed": handed}))
                token = _HANDED.set(handed)
                try:
                    made = call(name)
                finally:
                    _HANDED.reset(token)
                run, verdict = made if inputs["recover"] == "formal" else (made, None)
                if inputs["recover"] == "look" and not run_record(run)["valid"]:
                    raise LookNotValid(f"run {run_record(run)['name']}")  # the step is not done: the look can be made again
                step.done(**self.outputs(dict(step.inputs), run, verdict))
                result: tuple[Any, Any] = (run, verdict)
            else:
                outputs = step.outputs
                result = (RunRef.of(outputs["run"], start), VerdictRef(**outputs["verdict"]) if outputs.get("verdict") else None)
        if self.frames is not None and self.role in ("actor", "proposer") and step.outputs["run"].get("valid"):
            try:
                self.frames.permit(result[0])
            except Exception:  # noqa: BLE001 - a run without frames is still the role's to read
                pass
        return result

    def outputs(self, inputs: Mapping[str, Any], run: Any, verdict: Any) -> dict[str, Any]:
        """What the log keeps of a run: the run, whether it is valid, what it is charged; of a formal run its verdict and, for
        the first program, the Host's judgement by today's rule (``cycle_four.first_judgement``); and the recorded facts of
        its monitor and services, which decide nothing (``episodes.run_facts``)."""
        from friday_one.episodes import run_facts

        return {**self._charge_and_verdict(inputs, run, verdict), **run_facts(_get(run, "directory"))}

    def _charge_and_verdict(self, inputs: Mapping[str, Any], run: Any, verdict: Any) -> dict[str, Any]:
        record = run_record(run)
        key, recover = inputs["start"], inputs["recover"]
        if recover == "look":
            return {"run": record, "valid": record["valid"], "start": key}
        if recover == "practice":
            charged = {"runs": 1, "steps": int(record["steps"] if record["steps"] is not None else inputs["granted"])} if record["summary"] else {"runs": 0, "steps": 0}
            return {"run": record, "valid": record["valid"], "start": key, "formal": False, "charged": charged}
        told = verdict_record(verdict)
        valid = record["valid"] and told["valid"] and record["bundle_hash_ran"] in (None, inputs["bundle_hash"])
        outputs: dict[str, Any] = {"run": record, "start": key, "formal": True, "bundle_hash": inputs["bundle_hash"], "bundle": inputs["bundle"], "valid": valid, "counted": valid}
        if inputs.get("again") is not None:
            outputs["again"] = inputs["again"]
        if inputs.get("record") is not None:
            outputs["record"] = {"asked": inputs["record"], "taken": bool(inputs.get("record_taken"))}
        if not valid:
            return outputs
        outputs.update(verdict=told, met=met_of(told))
        if inputs["role"] == "actor" and inputs["stage"] == "develop":
            from friday_agent.cycle_four import first_judgement

            before = len(self.verdicts("develop"))
            outputs.update(index=before + 1, judgement=first_judgement(valid=True, primary=outputs["met"], revisions=before,
                                                                       limit=int(self.tc.campaign.budgets["first"]["revisions"])))
        return outputs

    def named(self, sid: str, step: Any) -> str | None:
        """The name the latest attempt of an episode step ran under: its own ``run_named``, or for runs the episodes name
        themselves the first ``run_named`` of the campaign's log after it."""
        events = self.tc.log.read()
        started = max((e["seq"] for e in events if e.get("step") == sid and e.get("kind") == "step_started"), default=0)
        mine = next((e for e in reversed(events) if e.get("step") == sid and e.get("kind") == "run_named" and e["seq"] > started), None)
        if mine is None:
            return None
        if mine.get("run"):
            return str(mine["run"])
        log = self.tc.campaign_log
        if log is None or mine.get("campaign_seq") is None:
            return None
        return next((str(e["run"]) for e in log.read() if e.get("kind") == "run_named" and e["seq"] > int(mine["campaign_seq"])), None)

    def found(self, name: str, step: Any, *, score: bool = False) -> tuple[str, Any, Any]:
        """``(complete|unscored|incomplete|absent, run, verdict)`` of a run a kill may have left: the episodes' ``find``
        when they have one, else their ``run_of``. A formal run that finished is read by the episodes' ``verdict``
        (``Episodes.verdict``: None while it is not scored); with ``score`` one that finished and was not scored (a kill
        between its summary and its scoring) is scored by their ``score`` (``Episodes.score``) and so adopted, not run
        again. One that cannot be scored now is ``unscored`` and is planned again."""
        finder = getattr(self.inner, "find", None)
        if finder is not None:
            state, run, verdict = finder(name)
        else:
            reader = getattr(self.inner, "run_of", None)
            if reader is None:
                return "unknown", None, None
            key = step.inputs["start"]
            start = self.make_start(key["task"], key["seed"], tuple(key["scene"]) if key.get("scene") else None)
            run = reader(name, step.inputs.get("purpose") or "", start)
            if _get(run, "summary") is None:
                return ("incomplete" if Path(_get(run, "directory")).exists() else "absent"), run, None
            state, verdict = "complete", None
        if state != "complete" or step.inputs.get("recover") != "formal" or verdict is not None:
            return state, run, verdict
        try:
            reading = getattr(self.inner, "verdict", None)
            verdict = reading(run) if reading is not None else None
            scoring = getattr(self.inner, "score", None)
            if verdict is None and score and scoring is not None:
                verdict = scoring(run)
        except Exception:  # noqa: BLE001 - a run that cannot be scored now is planned again
            verdict = None
        return ("complete", run, verdict) if verdict is not None else ("unscored", run, None)

    def adopt(self, sid: str, step: Any) -> dict[str, Any] | None:
        """After a kill: the outputs of an episode step whose run left a complete record (a formal run scored now if a kill
        came between its summary and its scoring), or None."""
        name = self.named(sid, step)
        if name is None:
            return None
        state, run, verdict = self.found(name, step, score=True)
        if state != "complete" or (step.inputs.get("recover") == "formal" and verdict is None):
            return None
        if step.inputs.get("recover") == "look" and not run_record(run)["valid"]:
            return None  # made again, as one that ended invalid is
        return self.outputs(dict(step.inputs), run, verdict)

    def run_state(self, sid: str, step: Any) -> tuple[str | None, str]:
        name = self.named(sid, step)
        return (None, "absent") if name is None else (name, self.found(name, step)[0])


# ---------------------------------------------------------------------------------------------- ports
def hold_kind(reason: str) -> str:
    """The kind of the held interval a stop of the orchestrator begins (``holds.jsonl``): ``subscription_hold`` (the usage
    line, the machine's or ``__main__.run``'s before any service starts), ``services_hold`` (the services may not start),
    ``operator_pause`` (asked, halted, an error), else ``interruption``."""
    if reason.startswith("usage_hold"):
        return "subscription_hold"
    if reason.startswith("services_hold"):
        return "services_hold"
    if reason in ("requested", "halted", "error"):
        return "operator_pause"
    return "interruption"


def close_turn(tc: Any, step: Any) -> None:
    """The ledger's session and the conversation's record of a turn a kill cut (``sessions.recover``), closed when the
    machine starts again: the next turn of the task may be another role's, and the ledger takes no session while one is
    open."""
    role, ledger = (step.inputs or {}).get("role"), getattr(tc, "sessions_ledger", None)
    if role is None or ledger is None:
        return
    from friday_one import sessions

    conversation = tc.conversation(str(role))
    state_file = getattr(conversation, "state_file", None)
    if isinstance(state_file, Path) and state_file.is_file() and conversation.state().get("in_progress") is not None:
        sessions.recover(conversation, ledger)


def _late_turn(tc: TaskContext, k: int, run: Any, verdict: Any, *, stage: str) -> Mapping[str, Any]:
    """The Actor's late revision: track F's challenge turn in the stage ``late-<k>``."""
    from friday_one import stage_develop

    return stage_develop.run_challenge_turn(tc, k, run, verdict, stage=stage)


@dataclasses.dataclass
class Ports:
    """What the machine calls.

    ``stages``: ``develop(tc) -> {outcome: frozen|stopped, bundle, verdicts}``, ``challenge(tc, bundle) -> {bundle,
    questions, revisions}``, ``curate(tc, final_bundle_or_None) -> {release: n | None, ...}``; optional ``late(tc, k, run,
    verdict) -> {bundle, ...}`` (the Actor's late revision; default ``stage_develop.run_challenge_turn`` in ``late-<k>``). ``episodes``: the Host's
    episodes (``look``, ``practice``, ``formal``, ``public_digest``, ``run_root``; optional ``name=`` and ``find(name)``).
    ``make_start(task, seed, scene)``. ``task_context(machine, index, task, log, episodes) -> TaskContext`` (the sessions,
    frames, library and guard of a task). ``bundles``: optional ``relink(bundle, library) -> bundle`` and ``sources(bundle)
    -> {program, kit, library}``. ``guard``: ``check(campaign) -> None | reason`` (the usage line).
    """

    stages: Mapping[str, Callable[..., Mapping[str, Any]]]
    episodes: Any
    make_start: Callable[[str, int, Any], Any]
    task_context: Callable[..., TaskContext]
    bundles: Any = None
    guard: Any = None


# ---------------------------------------------------------------------------------------------- the machine
@contextlib.contextmanager
def lock_of(campaign: Any) -> Iterator[bool]:
    """Whether no machine runs the campaign; while the block runs none can start. The lock is the process's: it ends with it,
    however that ends, and no process started from here has it."""
    campaign.lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock = os.open(campaign.lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            yield True
    finally:
        os.close(lock)


class Machine:
    """One campaign: its tasks in the order listed, each through :data:`STATES`."""

    def __init__(self, campaign: Campaign, ports: Ports, *, log_of: Callable[[Path], EventLog] | None = None, clock: Callable[[], float] = time.time) -> None:
        self.campaign, self.ports, self.clock = campaign, ports, clock
        self.log_of = log_of or (lambda path: EventLog(path, clock=clock))
        self.log = self.log_of(campaign.events_path)
        self._tasks: dict[int, TaskContext] = {}

    # ------------------------------------------------------------------ a task's context
    def tc(self, k: int) -> TaskContext:
        if k not in self._tasks:
            task = self.campaign.tasks[k - 1]
            place = task_dir(self.campaign, k)
            place.mkdir(parents=True, exist_ok=True)
            episodes = HostEpisodes(lambda k=k: self._tasks[k], self.ports.episodes, self.ports.make_start, curator_episodes=lambda k=k: self.curator_episodes(k),
                                    skill_episodes=lambda k=k: self.skill_episodes(k))
            tc = self.ports.task_context(self, k, task, self.log_of(place / "events.jsonl"), episodes)
            tc.campaign_log = self.log
            self._tasks[k] = tc
        return self._tasks[k]

    def curator_episodes(self, k: int) -> int:
        """B_e of round ``k`` with the carry-over of earlier rounds (at most the registered ceiling)."""
        return self._curator_rounds(k)[-1][1]

    def _curator_rounds(self, k: int) -> list[tuple[int, int, int]]:
        """``(round, its episodes with the carry-over, those it used)`` of the rounds 1 to ``k`` (0 used for ``k``)."""
        carried, told = 0, []
        for j in range(1, k):
            used = sum(1 for o in self.tc(j).episodes.runs("run:curator:") if o.get("counted"))
            told.append((j, self.campaign.curator_episodes(carried), used))
            carried = told[-1][1] - used
        return [*told, (k, self.campaign.curator_episodes(carried), 0)]

    def skill_episodes(self, k: int) -> int:
        """The episodes round ``k`` may use beyond those (``curator.skill_episodes`` ``allowance``): what the earlier rounds
        of its block of tasks left of the block's (:func:`friday_one.curation.allocation.block_left`)."""
        if methods.value(self.campaign, "curator.skill_episodes") != "allowance":
            return 0
        return allocation.block_left(k, self._curator_rounds(k)[:-1])

    # ------------------------------------------------------------------ boundaries
    def _boundary(self) -> None:
        state = self.log.state()
        if state.halted is not None:
            raise Halt(str(state.halted.get("why")))
        if state.stop_requested is not None:
            raise Stopped("requested")
        if not self.campaign.unchanged():
            raise Halt("campaign.json is no longer the file the campaign was initialized with")
        limits = self.campaign.budgets["campaign"]
        if limits.get("hours") is not None and state.initialized is not None and (self.clock() - float(state.initialized["time"])) / 3600.0 >= float(limits["hours"]):
            raise Halt(f"the campaign's window of {limits['hours']} hours is over")
        if limits.get("tokens") is not None or limits.get("episodes") is not None:
            tokens = episodes = 0
            for k in range(1, len(self.campaign.tasks) + 1):
                if task_dir(self.campaign, k).is_dir():
                    # What attempts without a step's end used is the campaign's as well (recovery: turn_charged; turn_held).
                    tokens += sum(int(event.get("budget_tokens") or 0) for event in self.tc(k).log.read() if event.get("kind") in (recovery.TURN_CHARGED, "turn_held"))
                    for step in self.tc(k).log.state().steps.values():
                        episodes += step.attempts if step.kind == "episode" else 0
                        usage = (step.outputs or {}).get("usage") or {} if step.kind == "turn" else {}
                        tokens += sum(int(usage.get(key) or 0) for key in ("input_tokens", "cache_creation_input_tokens", "output_tokens"))
            if limits.get("tokens") is not None and tokens >= int(limits["tokens"]) and (tokens or not stage_given.asked(self.campaign)):  # an evaluation's ceiling is 0
                raise Halt(f"the campaign's ceiling of {limits['tokens']} budget tokens is reached")
            if limits.get("episodes") is not None and episodes >= int(limits["episodes"]):
                raise Halt(f"the campaign's ceiling of {limits['episodes']} episodes is reached")

    def _once(self, log: EventLog, sid: str, effect: Callable[[], Mapping[str, Any]], **inputs: Any) -> dict[str, Any]:
        outputs = log.state().outputs(sid)
        if outputs is not None:
            return outputs
        self._boundary()
        return log.once(sid, effect, kind="cpu", **inputs)

    # ------------------------------------------------------------------ run
    def run(self, *, locked: bool = False) -> str:
        """Run from where the logs stand to the end, a stop or a halt: ``done``, ``requested``, ``usage_hold: ...`` or ``halted``.
        ``locked``: the caller holds the campaign's lock already (``__main__.run``, from before its first check)."""
        with contextlib.nullcontext(True) if locked else lock_of(self.campaign) as alone:
            if not alone:
                raise RuntimeError("another machine runs this campaign")
            initialized = self.log.state().initialized
            if initialized is None:
                raise RuntimeError("the campaign is not initialized (`python -m friday_one init`)")
            if initialized.get("campaign_sha256") != self.campaign.sha256:
                raise RuntimeError("the campaign was initialized with another campaign.json")
            self._start()
            try:
                if stage_given.asked(self.campaign):
                    stage_given.run(self)
                else:
                    for k in range(1, len(self.campaign.tasks) + 1):
                        task_order.take(self, k)
                        self._task(k)
                        checkpoints.take(self, k)
                    self._final_verification()
                    self.write_metrics("final")
                self._once(self.log, "C:done", lambda: {"tasks": len(self.campaign.tasks)})
                self.log.append("orchestrator_stopped", reason="done")
                return "done"
            except (Stopped, TaskStop) as stop:
                if isinstance(stop, TaskStop) and not stop.hold:
                    return self._halt(stop.reason)
                reason = stop.reason if isinstance(stop, TaskStop) else str(stop)
                self.log.append("orchestrator_stopped", reason=reason)
                return reason
            except Halt as halt:
                return self._halt(str(halt))
            except Exception as error:
                self.log.append("orchestrator_stopped", reason="error", error=f"{type(error).__name__}: {str(error)[:2000]}")
                raise

    def _halt(self, why: str) -> str:
        if self.log.state().halted is None:
            self.log.append("halted", why=why)
        self.log.append("orchestrator_stopped", reason="halted", why=why)
        return "halted"

    def _start(self) -> None:
        from friday_one.episodes import append_line

        state, now = self.log.state(), self.clock()
        # The stops since the last start, each the beginning of a held interval to the next one (or to now): the machine's
        # own, and those ``__main__.run`` writes before any service starts (its preflight's usage line, the services' refusal).
        after = state.last_start["seq"] if state.last_start is not None else -1
        stops = [event for event in self.log.read() if event.get("kind") == "orchestrator_stopped" and event["seq"] > after]
        lines = []
        if stops:
            ends = [float(stop["time"]) for stop in stops[1:]] + [now]
            lines = [(hold_kind(str(stop.get("reason") or "")), float(stop["time"]), end, str(stop.get("reason") or "") or None) for stop, end in zip(stops, ends)]
        elif state.starts and state.last_time is not None:  # a start after a kill: no stop on record
            lines = [("interruption", float(state.last_time), now, None)]
        self.campaign.holds_path.touch()
        for kind, began, end, reason in lines:
            if end > began:
                told = {"kind": kind, "start": began, "end": end, "seconds": end - began, "note": reason, "by": "machine"}
                append_line(self.campaign.holds_path, told, text=dumps(told))
        self.log.append("orchestrator_started", pid=os.getpid(), friday_one_sha256=source_digest(), campaign_sha256=self.campaign.sha256, identity=identity.read(self.campaign),
                        **({"programs": stage_given.programs_of(self.campaign)} if stage_given.asked(self.campaign) else {}), **self.line_raised())
        recovery.put_aside_cut(self.campaign, self.log)
        self._recover(self.log, None)
        for k in range(1, len(self.campaign.tasks) + 1):
            if (task_dir(self.campaign, k) / "events.jsonl").is_file():
                self._recover(self.tc(k).log, k)
                if not self.log.state().is_done(f"T{k}:settled"):
                    recovery.settle_turns(self.tc(k))

    def _recover(self, log: EventLog, k: int | None) -> None:
        """Every step a kill left open, by kind (B §3.3): a CPU step is done again; an episode with a complete record is
        adopted, any other is marked interrupted (never judged, never charged, planned again under a name of its own); a
        turn is marked interrupted (the session closes what its client left when the turn is taken again)."""
        state = log.state()
        for sid in list(state.open):
            step = state.steps[sid]
            if step.kind == "episode" and k is not None:
                episodes = self.tc(k).episodes
                adopted = episodes.adopt(sid, step)
                if adopted is not None:
                    log.append("step_done", step=sid, step_kind="episode", attempt=step.attempts, outputs=jsonable(adopted), recovery="adopted")
                    continue
                name, found = episodes.run_state(sid, step)
                log.interrupt(sid, how="run_interrupted", run=name, run_state=found)
            else:
                if step.kind == "turn" and k is not None:
                    close_turn(self.tc(k), step)
                    if recovery.adopt_turn(self.tc(k), step):  # its client had ended it: only the log's line was missing
                        continue
                log.interrupt(sid, how={"cpu": "redo", "turn": "turn_died"}.get(step.kind, "redo"))

    # ------------------------------------------------------------------ one task
    def _task(self, k: int) -> None:
        if self.log.state().is_done(f"T{k}:settled"):
            return
        tc = self.tc(k)
        self._open(tc, k)
        develop = self._develop(tc)
        if develop["judgement"] == "frozen":
            self._ordinary(tc, develop["bundle"])
            final = self._challenge(tc, self._late(tc, develop["bundle"]))
        else:
            final = None
            outcome.after_unresolved(self, tc)  # track U: the program kept, its ordinary start, its late revision; nothing by default
        curate = self._curate(tc, final)
        from friday_one import repair

        final = repair.after_curation(self, tc, final)  # option ``inquiry.repair``; under ``none`` (1.0) the same program, and nothing written
        transfer.run(self, tc, k, final)  # version adoption (`transfer.adoption`); nothing under the 1.0 rule
        self._settle(tc, k, develop, final, curate)

    def _open(self, tc: TaskContext, k: int) -> None:
        def effect() -> dict[str, Any]:
            previous = "L0" if k == 1 else self.log.state().outputs(f"T{k - 1}:settled")["library"]
            # The release every role of the task reads, pinned with its digests: what the Actor authors its program with.
            return {"task": tc.task, "index": k, "chosen_by": self.campaign.raw.get("chosen_by", "list"), "instruction": tc.instruction, "library": previous, "authored_with": self.release(previous),
                    **(carried.opened(self.log, tc.task) if carried.initial(self.campaign) else {}),
                    "starts": {"first": tc.episodes.first_key(), "ordinary": start_key(self.ports.make_start(tc.task, int(self.campaign.seeds["ordinary"]), None))}}

        self._once(tc.log, "machine:open", effect, task=tc.task, index=k)
        # As a formal run, a look that is not valid is made once more; then the operator reads why, and after the word is
        # given it is made again. A look is no trial of a program: nothing is charged to anyone, and only a valid one is read.
        for last in (False, True):
            if tc.log.state().is_done("machine:look"):
                break
            self._boundary()
            try:
                tc.episodes.bind("host", "open").look(self.ports.make_start(tc.task, int(self.campaign.seeds["first"]), None))
            except LookNotValid as error:
                if last:
                    raise Halt(f"the look of {tc.task} is not valid: the operator reads why ({error})") from None
        if not tc.log.state().outputs("machine:look")["valid"]:  # recorded as done by framework_one 1.0
            raise Halt(f"the look of {tc.task} is not valid: the operator reads why")

    def _develop(self, tc: TaskContext) -> dict[str, Any]:
        """``develop`` (the stage's, F) and ``first_judged``: the stage's outcome, checked against the Host's own judgement."""
        done = tc.log.state().outputs("machine:first_judged")
        if done is not None:
            return done
        self._boundary()
        told = self.ports.stages["develop"](tc)
        self._once(tc.log, "machine:develop", lambda: {"outcome": told.get("outcome"), "bundle_hash": bundle_hash_of(told.get("bundle"))})

        def effect() -> dict[str, Any]:
            host = tc.episodes.bind("actor", "develop")
            counted = host.verdicts("develop")
            last = counted[-1] if counted else None
            steps = tc.log.state().done_with("run:actor:develop:")
            first = next((index for index, (_sid, o) in enumerate(steps) if o.get("formal")), len(steps))
            accepting = next((index for index, (_sid, o) in enumerate(steps) if o.get("judgement") == "frozen"), None)
            practice = lambda part: sum(1 for _sid, o in part if not o.get("formal") and o["charged"]["runs"])  # noqa: E731
            record: dict[str, Any] = {"verdicts": len(counted), "revisions": max(0, len(counted) - 1), "practice_runs": practice(steps),
                                      "practice_runs_before_first_verdict": practice(steps[:first]),
                                      "practice_runs_before_accepting_verdict": None if accepting is None else practice(steps[:accepting]),
                                      "stage_outcome": told.get("outcome")}
            if last is not None and last.get("judgement") == "frozen":
                if told.get("outcome") != "frozen" or bundle_hash_of(told.get("bundle")) != last["bundle_hash"]:
                    raise Halt("the develop stage and the Host's record of its verdicts disagree: the operator reads why")
                return {**record, "judgement": "frozen", "bundle": last["bundle"], "bundle_hash": last["bundle_hash"], "run": last["run"]["name"],
                        "accepted_at_verdict": last["index"]}
            if told.get("outcome") == "frozen":
                raise Halt("the develop stage says frozen and the Host has no valid verdict that froze it: the operator reads why")
            return {**record, "judgement": "stopped", "bundle": None, "why": "every verdict run was used" if last is not None and last.get("judgement") == "stopped"
                    else "the stage ended without a program that met the outcome"}

        return self._once(tc.log, "machine:first_judged", effect)

    def _ordinary(self, tc: TaskContext, bundle: Any) -> None:
        """The frozen first program from the ordinary start (zero tokens), repeated once if not valid."""
        host = tc.episodes.bind("host", "ordinary")
        start = self.ports.make_start(tc.task, int(self.campaign.seeds["ordinary"]), None)
        while True:
            runs = [o for o in host.runs("run:host:ordinary:")]
            if any(o.get("valid") for o in runs) or len(runs) >= 2:
                return
            self._boundary()
            host._run("run:host:ordinary:", "ordinary", start, lambda name: host._call(host.inner.formal, bundle, start, PURPOSE["frozen"], name=name),
                      {"recover": "formal", "bundle_hash": bundle_hash_of(bundle), "bundle": jsonable(bundle), "purpose": PURPOSE["frozen"]})

    # ------------------------------------------------------------------ the late revision
    @staticmethod
    def _signs(outputs: Mapping[str, Any]) -> list[str]:
        """The registered signs of a valid formal run as the log keeps it (``learning_cycle.counterexample_signs``: not
        completed, a step that did not end as its skill predicts, a principle answered ``violated``)."""
        from friday_one.tools_proposer import signs_of

        verdict, record = outputs.get("verdict") or {}, outputs.get("run") or {}
        return list(signs_of({"run": record.get("name"), "directory": record.get("directory"), "completed": verdict.get("completed"),
                              "principles": verdict.get("principles") or {}})[0])

    @staticmethod
    def _event_once(log: EventLog, kind: str, key: str, **fields: Any) -> None:
        if not any(event.get("kind") == kind and event.get("key") == key for event in log.read()):
            log.append(kind, key=key, **fields)

    def _late(self, tc: TaskContext, bundle: Any) -> Any:
        """The late revision (``budgets.challenge.late_revisions``; framework 0.60.0, ``cycle_five`` rule 1, as its host
        reads the run from the ordinary start, ``judge_ordinary``): when the valid run of the frozen program from the
        ordinary start shows a sign, that run goes to the Actor in a revision of its own (stage ``late-<k>``, the
        challenge revision's quotas, token ceiling and fixed message, the run under a neutral name with its registered
        verdict). The Host retests the revision from the failing start and from every start the earlier program has a
        valid run from (``cycle_five.retest_of``); it replaces the frozen program only when no retest shows a sign and
        every one is valid, else the earlier program stands. Both runs stay on record (``late_counterexample``,
        ``late_revision_tested``); the task's ordinary-start figure stays its first run. Returns the program the
        challenge is given."""
        done = tc.log.state().outputs("machine:late")
        if done is not None:
            return done["bundle"]
        from friday_agent import cycle_five
        from friday_one import stage_challenge

        from friday_one.metrics import start_figure

        limit = int(self.campaign.budgets["challenge"].get("late_revisions") or 0)
        ordinary = tc.episodes.bind("host", "ordinary").runs("run:host:ordinary:")
        valid = [o for o in ordinary if o.get("valid")]
        run = valid[0] if valid else None
        signs = self._signs(run) if run is not None else []
        figure = start_figure(ordinary)  # met, unsuccessful, invalid (runs made, none valid: no sign and no pass) or missing
        if run is None or not signs:
            why = ("the run from the ordinary start was not valid after its repeat: no sign, no late revision" if figure == "invalid"
                   else "no run from the ordinary start was made" if run is None else "the run from the ordinary start shows no sign")
            return self._once(tc.log, "machine:late", lambda: {"bundle": jsonable(bundle), "counterexample": None, "why": why, "ordinary_figure": figure})["bundle"]
        goes = limit > 0
        found = self._once(tc.log, "machine:late:found", lambda: (self._event_once(
            tc.log, LATE_COUNTEREXAMPLE, "late-1", task=tc.task, run=run["run"]["name"], start=run["start"], signs=signs, met=run.get("met"),
            program=run.get("bundle_hash"), library=tc.log.state().outputs("machine:open")["library"], goes_to_the_actor=goes, handed_as="e01" if goes else None,
            why_not=None if goes else "no late revision is registered",
            what="the frozen program's run from the ordinary start the Host drew shows a sign: no question of the Proposer is behind it"),
            {"run": run["run"]["name"], "signs": signs, "goes_to_the_actor": goes})[1])
        if not found["goes_to_the_actor"]:
            return self._once(tc.log, "machine:late", lambda: {"bundle": jsonable(bundle), "counterexample": found["run"], "revision": None, "taken": False,
                                                              "why": "no late revision is registered"})["bundle"]
        from friday_one.episodes import Run
        from friday_one.task import TurnsUsed

        k, stage = 1, "late-1"
        start = self.ports.make_start(tc.task, int(self.campaign.seeds["ordinary"]), None)
        handed = Run(name="e01", directory=Path(run["run"]["directory"]), host_dir=Path(run["run"]["host_dir"] or "/nonexistent"), purpose=run["run"].get("purpose") or "",
                     start=start, valid=True, summary=None)
        verdict = VerdictRef(True, run["verdict"].get("completed"), dict(run["verdict"]["principles"]))
        turn = self.ports.stages.get("late") or (lambda tc, k, run, verdict: _late_turn(tc, k, run, verdict, stage=f"late-{k}"))
        self._boundary()
        try:
            revised = dict(turn(tc, k, handed, verdict) or {})
        except TurnsUsed:  # the Actor's turns or the stage's tokens are used: no revision, the earlier program stands
            revised = {"outcome": "stopped", "bundle": None, "ended_by": "turns_used"}
        revision = revised.get("bundle") if bundle_hash_of(revised.get("bundle")) is not None else None
        retests: list[dict[str, Any]] = []
        if revision is not None:
            first = int(self.campaign.seeds["first"])
            earlier = stage_challenge._verdict_runs(tc, bundle) or [{"run": "registered", "handed": f"start-{first}", "cases": "start", "case": str(first), "signs": [], "seed": first}]
            seed = int(run["start"]["seed"])
            earlier.append({"run": run["run"]["name"], "handed": f"start-{seed}", "cases": "start", "case": str(seed), "signs": signs, "seed": seed})
            known = {(str(item["cases"]), str(item["case"])): item for item in earlier}
            host = stage_challenge.retest_context(tc, stage)
            # Then every protected start the earlier version has no run from (stage_challenge.protected_starts).
            protected = self._once(tc.log, f"machine:{stage}:protected", lambda: stage_challenge.protect(tc, bundle))["starts"]
            for j, item in enumerate(stage_challenge.with_protected(cycle_five.retest_of(earlier), protected), 1):
                self._boundary()
                retests.append(stage_challenge._retest_run(tc, host, f"machine:{stage}:retest:{j}", revision,
                                                           {**known.get((str(item["cases"]), str(item["case"])), {}), **item}))
        else:
            protected = []

        def effect() -> dict[str, Any]:
            still = [test["handed"] for test in retests if not test["valid"] or test["signs"]]
            taken = revision is not None and not still
            if revision is not None:
                failed = stage_challenge.protected_failed(retests, protected)
                self._event_once(tc.log, LATE_TESTED, stage, task=tc.task, revision=bundle_hash_of(revision), parent=bundle_hash_of(bundle), taken=taken,
                                 starts=[{"start": test["handed"], "failed_before": test["failed_before"], "before": test.get("before"), "after": test["run"],
                                          "valid": test["valid"], "signs_after": test["signs"], "met": met_of(test) if test.get("valid") else None} for test in retests],
                                 still_shows_a_sign_from=still, evidence=[test["run"] for test in retests], protected_failed=failed,
                                 what="the late revision was run from the failing start, from every start the version before it had a valid run from and from "
                                      "every protected start; both versions stay on record")
                stage_challenge.protected_reads(tc, f"machine:{stage}", stage, None, revision, retests, protected)
            return {"bundle": jsonable(revision if taken else bundle), "counterexample": found["run"], "revision": jsonable(revision), "taken": taken,
                    "ended_by": revised.get("ended_by"), "retests": [{key: test.get(key) for key in ("handed", "run", "valid", "signs", "failed_before")} for test in retests],
                    # The revision's retest from the ordinary start: an invalid one (after its repeat) is met None, no evidence; none made, None.
                    "ordinary_after": next(({"valid": bool(test["valid"]), "met": met_of(test) if test["valid"] else None}
                                            for test in retests if test["handed"] == f"start-{int(run['start']['seed'])}"), None)}

        return self._once(tc.log, "machine:late", effect)["bundle"]

    def _challenge(self, tc: TaskContext, bundle: Any) -> Any:
        done = tc.log.state().outputs("machine:challenge")
        if done is not None:
            return done["bundle"]
        self._boundary()
        told = self.ports.stages["challenge"](tc, bundle)
        final = told.get("bundle") or bundle
        return self._once(tc.log, "machine:challenge", lambda: {"bundle": jsonable(final), "bundle_hash": bundle_hash_of(final), "questions": jsonable(told.get("questions")),
                                                                "revisions": told.get("revisions")})["bundle"]

    def _curate(self, tc: TaskContext, final: Any) -> dict[str, Any]:
        done = tc.log.state().outputs("machine:curate")
        if done is not None:
            return done
        self._boundary()
        told = self.ports.stages["curate"](tc, final)
        return self._once(tc.log, "machine:curate", lambda: {"result": jsonable(told)})

    def _settle(self, tc: TaskContext, k: int, develop: Mapping[str, Any], final: Any, curate: Mapping[str, Any]) -> None:
        """The task's end. ``authored_with``: the release the task opened with (``machine:open``, its digests pinned
        then), with which the Actor authored the program; ``released_after``: the release this task's curation cut, or
        the same release when none was cut (``library``, the next task's, and ``previous`` as before)."""
        def effect() -> dict[str, Any]:
            opened = tc.log.state().outputs("machine:open")
            previous = opened["library"]
            release = (curate.get("result") or {}).get("release")
            library = f"L{release}" if isinstance(release, int) and not isinstance(release, bool) else previous
            authored = opened.get("authored_with") or self.release(previous)  # a task opened before the field was written: read now
            released = dict(authored) if library == previous else self.release(library)
            provenance = self._provenance(tc, final, authored, released) if final is not None else None
            return {"task": tc.task, "resolved": develop["judgement"] == "frozen", "judgement": develop["judgement"], "final_bundle": jsonable(final),
                    "final_bundle_hash": bundle_hash_of(final), "library": library, "previous": previous, "changed": library != previous,
                    "authored_with": authored, "released_after": released, "provenance": provenance, **outcome.settled_fields(tc)}

        settled = self._once(tc.log, "machine:settle", effect)
        self._once(self.log, f"T{k}:settled", lambda: dict(settled))
        self.write_metrics(f"T{k}")

    def write_metrics(self, when: str) -> None:
        """``metrics.jsonl`` made again from the logs; a failure is kept beside it and stops nothing (``status`` makes it again)."""
        from friday_one import metrics

        try:
            metrics.write(self.campaign)
        except Exception as error:  # noqa: BLE001
            with open(self.campaign.dir / "metrics.errors", "a", encoding="utf-8") as stream:
                stream.write(f"{when}: {type(error).__name__}: {str(error)[:1000]}\n")

    def release(self, release: str | None) -> dict[str, Any]:
        """A library release by its id and digests (``provenance.release_identity``: the store's ``L<n>.json`` and its
        SHA-256, none for L0; the package the Host registered for it and its manifest SHA-256)."""
        from friday_one import provenance
        from friday_one.curation.ports import package_label

        package = package_label(self.campaign, release) if isinstance(release, str) and re.fullmatch(r"L\d+", release) else None
        return provenance.release_identity(self.campaign.run_root / "host_only" / "dev" / "packages", self.campaign.store_dir / "releases", release, package)

    def _provenance(self, tc: TaskContext, final: Any, authored: Mapping[str, Any], released: Mapping[str, Any]) -> dict[str, Any] | None:
        """``provenance/T<k>.json`` of the task's final program: its functions by origin, the library ones by the release
        it was authored with (``library_version``), and both releases (``authored_with``, ``released_after``)."""
        sources = getattr(self.ports.bundles, "sources", None)
        if sources is None:
            return None
        from friday_one import provenance

        told = sources(final)
        h = bundle_hash_of(final)
        runs = [RunRef.of(o["run"]) for _sid, o in tc.log.state().done_with("run:") if o.get("formal") and o.get("bundle_hash") == h and o.get("valid")]
        record = provenance.of_program(told.get("program") or "", kit=told.get("kit") or {}, library=told.get("library") or {},
                                       library_version=authored.get("release"), runs=runs)
        target = self.campaign.provenance_dir / f"T{tc.index}.json"
        provenance.write(target, {"task": tc.task, "bundle_hash": h, "authored_with": dict(authored), "released_after": dict(released), **record})
        return {"file": str(target), "functions": len(record["functions"]), "by_origin": record["by_origin"],
                "authored_with": authored.get("release"), "released_after": released.get("release")}

    # ------------------------------------------------------------------ the final verification
    def _final_verification(self) -> None:
        """After the last task, at zero tokens: each final program, linked against the final library, from its registered
        start, its ordinary start and the fresh starts no role saw (design §11)."""
        from friday_one import stage_final

        stage_final.run(self)

    # ------------------------------------------------------------------ status
    def line_raised(self) -> dict[str, Any]:
        """What the status and the record of a start say where the operator raised the usage line; nothing where nobody did."""
        from friday_one import usage

        told = [{key: event[key] for key in ("time", "line_pct", "registered_pct", "windows", "by", "note")} for event in usage.raised(self.campaign)]
        return {usage.RAISED: told} if told else {}

    def status(self) -> dict[str, Any]:
        tasks = []
        for k, task in enumerate(self.campaign.tasks, 1):
            row: dict[str, Any] = {"task": task, "T": f"T{k}", "passed": []}
            if (task_dir(self.campaign, k) / "events.jsonl").is_file():
                state = self.tc(k).log.state()
                marks = (("open", "machine:look"), ("first_judged", "machine:first_judged"), ("ordinary", "run:host:ordinary:1"), ("challenge", "machine:challenge"),
                         ("curate", "machine:curate"), ("settle", "machine:settle"))
                row.update(passed=[name for name, sid in marks if state.is_done(sid)], open_steps=list(state.open), first=state.outputs("machine:first_judged"),
                           settled=state.outputs("machine:settle"))
            tasks.append(row)
        return {"campaign": self.campaign.name, "campaign_sha256": self.campaign.sha256, **self.log.state().view(), "tasks": tasks, "final": self.log.state().outputs("F:done"),
                **({"evaluation": self.log.state().outputs("E:done")} if stage_given.asked(self.campaign) else {}), **self.line_raised()}


# ---------------------------------------------------------------------------------------------- L0, the tree, initialization
def make_l0(campaign: Campaign, *, by: str, tool_names: Sequence[str] | None = None) -> dict[str, Any]:
    """The empty library the campaign starts with (B §8), by today's three calls as ``deploy/host/register.py`` makes it:
    ``common_package.cold_library``, ``development.register_package``, ``library.release_initial``, below the run root."""
    from friday_agent import common_package, development, library
    from friday_agent.rehearsal import Places

    where = Places(root=campaign.run_root, config=campaign.dir / "no-login")
    label = f"{campaign.tag}-l0"
    names = list(tool_names) if tool_names is not None else pool_tool_names(campaign.pool)
    package = where.host_only / "dev" / "packages" / label
    done = []
    if not package.exists():
        source = where.host_only / f"{label}-cold-source"
        if source.exists():
            shutil.rmtree(source)
        common_package.cold_library(source, tool_names=names)
        development.register_package(where, label, source, by=by, note="the cold library Friday 1.0 starts with (common_package.cold_library)", tool_names=names)
        shutil.rmtree(source)
        done.append("package")
    root = where.host_only / "library"
    if not (root / "L0").exists():
        library.release_initial(root, "L0", package, label=label, by=by, note="the empty library Friday 1.0 starts with: no skill shared, no function defined")
        done.append("L0")
    return {"label": label, "library_root": str(root), "package": str(package), "done": done, "tool_names": names}


def pool_tool_names(pool: str) -> list[str]:
    """The public tools of a pool, as ``deploy/host/register.py`` reads them (a plan's real adapter; nothing is built)."""
    from friday_agent import development, libero_episode

    prefix = libero_episode.pool_terms(pool)["prefixes"][0] + "-"
    plan = next(plan for name, plan in sorted(libero_episode.plans().items()) if name.startswith(prefix))
    return list(development._real_documentation(plan)[1])


@functools.lru_cache(maxsize=1)
def source_digest() -> str:
    """SHA-256 of ``friday_one``'s own sources (outside the framework's code hash) as this process first read them:
    recorded at every start."""
    root = Path(__file__).resolve().parent
    hasher = hashlib.sha256()
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" not in path.parts:
            hasher.update(path.relative_to(root).as_posix().encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return hasher.hexdigest()


def tree_identity(campaign: Campaign) -> dict[str, Any]:
    """The frozen tree's fingerprint against the registered one, and that this process imports the framework from it. A
    rehearsal records both and refuses neither."""
    import friday_agent
    from friday_agent.versions import tree_hash

    sources = campaign.tree / "src" / "friday_agent"
    found = tree_hash(sources) if sources.is_dir() else None
    imported = Path(friday_agent.__file__).resolve().parent
    told = {"tree": str(campaign.tree), "code_hash": found, "registered": campaign.framework.get("code_hash"), "version": campaign.framework.get("version"),
            "imported_from": str(imported), "imported_version": friday_agent.FRAMEWORK_VERSION}
    if not campaign.rehearsal:
        if found is None or found != campaign.framework.get("code_hash"):
            raise ValueError(f"{sources} is not the registered frozen tree ({found} against {campaign.framework.get('code_hash')})")
        if imported != sources.resolve():
            raise ValueError(f"this process imports friday_agent from {imported}, not from the frozen tree {sources}")
        if friday_agent.FRAMEWORK_VERSION != campaign.framework.get("version"):
            raise ValueError("the imported framework's version is not the registered one")
    return told


def initialize(campaign: Campaign, *, by: str, tool_names: Sequence[str] | None = None, l0: Callable[..., Mapping[str, Any]] | None = None,
               log: EventLog | None = None) -> dict[str, Any]:
    """The campaign's places and L0, then ``campaign_initialized`` once (again: nothing, for the same campaign.json)."""
    log = log or EventLog(campaign.events_path)
    initialized = log.state().initialized
    if initialized is not None:
        if initialized.get("campaign_sha256") != campaign.sha256:
            raise ValueError("the campaign was initialized with another campaign.json")
        return dict(initialized)
    for sid in list(log.state().open):  # an init a kill stopped: its CPU steps are done again
        log.interrupt(sid, how="redo")
    tree = tree_identity(campaign)
    for place in (campaign.run_root, campaign.conversations, campaign.store_dir, campaign.provenance_dir):
        place.mkdir(parents=True, exist_ok=True)
    if stage_given.asked(campaign):  # no role reads a library: the checkpoint's programs, and nothing is begun
        given = log.once("C:checkpoint", lambda: stage_given.install(campaign))
        return log.append("campaign_initialized", campaign_sha256=campaign.sha256, tasks=list(campaign.tasks), chosen_by="list", model=None, effort=None, tree=tree, library=None,
                          l0=None, evaluation={key: given[key] for key in ("manifest_sha256", "programs", "host_code_hash", "programs_code_hash")},
                          friday_one_sha256=source_digest(), by=by)
    recovery.put_aside_cut(campaign, log)
    starting = carried.make_l0 if carried.initial(campaign) else make_l0  # another campaign's library, or the empty one
    made = log.once("C:L0", lambda: dict((l0 or starting)(campaign, by=by, tool_names=tool_names)))
    if made.get("installed") and not any(event.get("kind") == carried.EVENT for event in log.read()):
        log.append(carried.EVENT, **made["installed"])
    return log.append("campaign_initialized", campaign_sha256=campaign.sha256, tasks=list(campaign.tasks), chosen_by=campaign.raw.get("chosen_by", "list"), model=campaign.model, effort=campaign.effort,
                      tree=tree, library="L0", l0=made, friday_one_sha256=source_digest(), by=by)


# ---------------------------------------------------------------------------------------------- the usage line
class UsageGuard:
    """Holds before a turn at the registered usage line (design §10), as the newest reading of the campaign's own sessions
    says it (:func:`friday_one.usage.newest`, ``<campaign dir>/usage/watch.json``, which :func:`friday_one.sessions.run_turn`
    writes from every ``rate_limit_event`` of its streams): paid extra usage drawn on, a window ``rejected``, or a window at
    or over its line (``usage.hold_seven_day_pct``, ``usage.hold_five_hour_pct``) holds, unless that window's reset time
    has passed. The age of a reading holds nothing by itself: readings come only from our own turns, so one is old
    whenever episodes ran, and the turn's own first event is the fresh reading (the session ends the turn there when it is
    over a line; under ``usage.at_seven_day_line: finish_turn`` a later reading over a longer window's line is left to this
    guard). No reading at all holds, unless ``usage.first_reading`` is ``"not_required"`` (a rehearsal); the first
    one comes from ``deploy/checks/one_probe.py``, whose ``usage/watch.json`` the operator copies into
    ``<campaign dir>/usage/``. ``usage.watch_file`` and ``usage.max_age_s`` are no longer read."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self.clock = clock

    def check(self, campaign: Campaign) -> str | None:
        from friday_one import usage

        reading = usage.newest(campaign)
        if reading is None:
            return usage.no_reading_reason() if usage.first_reading_required(campaign) else None
        return usage.hold_reason(campaign, reading, now=self.clock())
