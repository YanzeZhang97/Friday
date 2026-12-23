"""Stand-ins for a walk of the machine on CPU (design §13 step 2): episodes, turns and the three stage bodies.

Nothing here starts a process, a model or a simulator. :class:`Episodes` writes a run's records as a real run leaves
them (``public/<name>/``, ``host_only/<name>/summary.json``) and says its outcome from a script; :class:`Turns` stands in
for ``sessions.run_turn`` and plays the role's script through the role's tools as a client would, so the episodes a
turn asks for run inside its step; :func:`develop`, :func:`challenge` and :func:`curate` are the stage bodies the walk
uses behind the stage contract (``run(tc, ...)``) until the stages of their tracks replace them. Every text is
written new and says nothing of any task.

The walk (:func:`walk_ports`): the first program is accepted at the second verdict; the Proposer asks one question
whose one trial shows a sign; the Actor revises once from it; the retest meets the outcome; a Curator round publishes
one provisional entry. ``accept`` and ``invalid`` change the script for the invariant tests.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from friday_one.task import TaskContext, TurnsUsed

TEXT = {
    "actor": "You write and revise a program for one task. Use the Host's tools; submit a version when you expect it to meet the outcome.",
    "proposer": "You ask questions of a frozen program by trial runs you design. Record what you predict before each trial.",
    "curator": "You decide what of this task's programs the library offers, under the Host's checks.",
    "develop": "Write the program for this task and submit it when you expect it to complete the task and meet both principles.",
    "develop_again": "Your last version did not meet the outcome. Revise it and submit again.",
    "challenge": "A trial run of the frozen program, {run}, showed a sign of a counterexample. You may revise the program and submit a version.",
    "propose": "The program of this task is frozen. Ask your questions.",
    "curate": "This task closed. Consider what of it the library should offer.",
}


def bundle_of(task: str, label: str, session_dir: Path) -> dict[str, Any]:
    return {"session_dir": str(session_dir), "label": label, "bundle_hash": hashlib.sha256(f"{task}|{label}".encode()).hexdigest()}


# ---------------------------------------------------------------------------------------------- episodes
@dataclasses.dataclass
class Episodes:
    """Stand-in episodes. A run's outcome: met when its bundle's label is in ``accept`` and its scene is not in
    ``signs`` (scene label -> labels showing a sign there); not valid for the ``(label, n)`` in ``invalid``, n counting
    the formal runs of that label."""

    run_root: Path
    accept: set[str] = dataclasses.field(default_factory=lambda: {"v2", "v3"})
    signs: dict[str, set[str]] = dataclasses.field(default_factory=lambda: {"q1": {"v2"}})
    invalid: set[tuple[str, int]] = dataclasses.field(default_factory=set)
    steps: int = 300
    made: list[str] = dataclasses.field(default_factory=list)

    def _write(self, name: str, purpose: str, start: Any, *, valid: bool, bundle_hash: str | None, verdict: Mapping[str, Any] | None, steps: int,
               label: str | None = None) -> Any:
        from friday_one.episodes import Run

        public, host = self.run_root / "public" / name, self.run_root / "host_only" / name
        public.mkdir(parents=True, exist_ok=True)
        host.mkdir(parents=True, exist_ok=True)
        (public / "public_record.jsonl").write_text(json.dumps({"step": 0}) + "\n", encoding="utf-8")
        summary = {"valid": valid, "steps": steps, "bundle_hash": bundle_hash, "purpose": purpose, "label": label}
        if verdict is not None:
            (host / "verdict.json").write_text(json.dumps(verdict, sort_keys=True), encoding="utf-8")
        (host / "summary.json").write_text(json.dumps(summary, sort_keys=True), encoding="utf-8")
        self.made.append(name)
        return Run(name=name, directory=public, host_dir=host, purpose=purpose, start=start, valid=valid, summary=summary)

    def look(self, start: Any, *, name: str) -> Any:
        return self._write(name, "look", start, valid=True, bundle_hash=None, verdict=None, steps=0)

    def practice(self, submission_dir: Any, start: Any, *, max_steps: int | None = None, cancelled: Any = None, name: str) -> Any:
        return self._write(name, "practice", start, valid=True, bundle_hash=None, verdict=None, steps=min(self.steps, max_steps or self.steps))

    def formal(self, bundle: Mapping[str, Any], start: Any, purpose: str, *, name: str) -> tuple[Any, Any]:
        from friday_one.episodes import Verdict

        label = str(bundle["label"]).split("-final")[0]
        host = self.run_root / "host_only"
        made = sum(1 for path in host.glob("*/summary.json") if json.loads(path.read_text(encoding="utf-8")).get("label") == label) if host.is_dir() else 0
        valid = (label, made + 1) not in self.invalid
        scene = start.scene[0] if getattr(start, "scene", None) else None
        met = label in self.accept and label not in self.signs.get(scene or "", set())
        verdict = {"valid": valid, "completed": met if valid else None, "principles": {"principle_1": "met" if met else "violated", "principle_2": "met"} if valid else {}}
        run = self._write(name, purpose, start, valid=valid, bundle_hash=bundle["bundle_hash"], verdict=verdict, steps=self.steps, label=label)
        return run, Verdict(valid=verdict["valid"], completed=verdict["completed"], principles=dict(verdict["principles"]))

    def find(self, name: str) -> tuple[str, Any, Any]:
        from friday_one.episodes import Run, Start, Verdict

        host = self.run_root / "host_only" / name
        if not (host / "summary.json").is_file():
            return ("incomplete" if host.exists() else "absent"), None, None
        summary = json.loads((host / "summary.json").read_text(encoding="utf-8"))
        told = json.loads((host / "verdict.json").read_text(encoding="utf-8")) if (host / "verdict.json").is_file() else None
        run = Run(name=name, directory=self.run_root / "public" / name, host_dir=host, purpose=summary["purpose"], start=Start("?", 0), valid=summary["valid"], summary=summary)
        return "complete", run, None if told is None else Verdict(**told)

    def public_digest(self, run: Any) -> dict[str, Any]:
        return {"run": run.name, "steps": (run.summary or {}).get("steps")}


# ---------------------------------------------------------------------------------------------- turns
class Script:
    """A role's actions in one turn, as a client would make them through the tools: ``act()`` once per turn."""

    def __init__(self, act: Callable[[], None]) -> None:
        self.act = act


class Turns:
    """A stand-in of ``sessions.run_turn``: plays the turn's :class:`Script` and records what each role was sent."""

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    def __call__(self, conversation: Any, message: str, tools: Any, campaign: Any, *, system_prompt: str, dossier: Any, phase: str) -> dict[str, Any]:
        self.sent.append({"role": conversation.role, "message": message, "dossier": dossier() if callable(dossier) else dossier})
        if isinstance(tools, Script):
            tools.act()
        return {"ended": "ok", "usage": {"input_tokens": 100, "cache_creation_input_tokens": 10, "output_tokens": 50}, "context_tokens": 2000,
                "last_request_at": 0.0, "session_id": "standin", "interrupted": False, "start": "first", "tools_connected": True, "text": "done",
                "wall_s": 1.0, "external_s": 0.5}


def _start(tc: TaskContext, seed: int, scene: tuple[str, str] | None = None) -> Any:
    from friday_one.episodes import Start

    return Start(tc.task, seed, scene)


def _session_dir(tc: TaskContext, label: str) -> Path:
    place = tc.dir / "actor" / "work" / "submissions" / label
    place.mkdir(parents=True, exist_ok=True)
    return place


# ---------------------------------------------------------------------------------------------- stage bodies
def develop(tc: TaskContext) -> dict[str, Any]:
    """The stand-in Actor of ``develop``: one practice run, then one verdict per turn (``v1``, ``v2``, ...) until the
    Host's judgement closes the first program."""
    ctx = tc.context("actor", "develop")
    host = ctx.episodes
    first = _start(tc, int(tc.campaign.seeds["first"]))

    def act() -> None:  # turn n submits version n; a turn taken again after a kill does what of it is not on record
        n = 1 + sum(1 for sid, step in tc.log.state().steps.items() if sid.startswith("turn:actor:develop:") and step.state == "done")
        if len(host.verdicts("develop")) >= n:
            return
        if n == 1 and not host.used()["runs"]:
            host.practice(_session_dir(tc, "practice"), first, max_steps=1000)
        label = f"v{n}"
        host.formal(bundle_of(tc.task, label, _session_dir(tc, label)), first, "development_revision")

    try:
        while tc.turn_unfinished("actor", "develop") or host.closed() is None:
            message = TEXT["develop"] if not host.verdicts("develop") else TEXT["develop_again"]
            tc.turn("actor", "develop", message, Script(act), system_prompt=TEXT["actor"])
    except TurnsUsed:
        pass
    verdicts = host.verdicts("develop")
    frozen = bool(verdicts) and verdicts[-1].get("judgement") == "frozen"
    return {"outcome": "frozen" if frozen else "stopped", "bundle": verdicts[-1]["bundle"] if frozen else None, "verdicts": verdicts}


def challenge(tc: TaskContext, bundle: Mapping[str, Any]) -> dict[str, Any]:
    """The stand-in challenge: one question with one trial (scene ``q1``); on a sign the Actor revises once (``v3``) from
    the trial's start and the registered start; the retest; the Proposer finishes."""
    from friday_one import questions

    pctx = tc.context("proposer", "challenge")
    proposer = pctx.episodes
    first = _start(tc, int(tc.campaign.seeds["first"]))
    trial = _start(tc, int(tc.campaign.seeds["trials"][0]), ("q1", "d01"))
    revised = bundle_of(tc.task, "v3", _session_dir(tc, "v3"))
    trial_runs = lambda: [o for o in proposer.runs("run:proposer:") if o.get("valid") and o["bundle_hash"] == bundle["bundle_hash"]]  # noqa: E731
    retested = lambda: [o for o in proposer.runs("run:proposer:") if o["bundle_hash"] == revised["bundle_hash"]]  # noqa: E731

    def ask() -> None:  # the Proposer's turn does what is next: its question and trial, or the retest of a revision
        if trial_runs():
            if tc.log.state().is_done("challenge:revision:1") and not retested():
                proposer.formal(revised, trial, "frozen_check")
            return
        events = tc.log.read()
        if not any(event.get("kind") == questions.QUESTION for event in events):
            tc.log.append(questions.QUESTION, task=tc.task, question="q1", number=1, retest_of=None, text="does the grasp survive a rotated approach to the object",
                          assumption="the approach angle is free", exercises=["grasp"], notes=None, trials=[{"name": "rotated", "neutral": "d01"}],
                          program=bundle["bundle_hash"], label=bundle["label"])
        proposer.formal(bundle, trial, "frozen_check")

    while tc.turn_unfinished("proposer", "challenge") or not trial_runs():
        tc.turn("proposer", "challenge", TEXT["propose"], Script(ask), system_prompt=TEXT["proposer"])
    shown = trial_runs()[0]
    final = dict(bundle)
    revisions = 0
    if not shown.get("met"):
        tc.context("actor", "challenge-1")
        while tc.turn_unfinished("actor", "challenge-1") or not tc.log.state().done_with("turn:actor:challenge-1:"):  # the Actor submits v3
            tc.turn("actor", "challenge-1", TEXT["challenge"].format(run=shown["run"]["name"]), Script(lambda: None), system_prompt=TEXT["actor"])
        host = tc.episodes.bind("host", "challenge-1")  # the Host retests the revision: its own runs, not the Actor's
        for start in (trial, first):
            host.formal(revised, start, "frozen_check")
        runs = [o for o in host.runs("run:host:challenge-1:") if o["bundle_hash"] == revised["bundle_hash"]]
        if all(o.get("met") for o in runs):
            tc.log.once("challenge:revision:1", lambda: (_append_once(tc, questions.REVISION, cites=[shown["run"]["name"]], code_changed=True, scope_changed=False,
                                                                       program=revised["bundle_hash"]), {"program": revised["bundle_hash"]})[1])
            final, revisions = revised, 1
            while tc.turn_unfinished("proposer", "challenge") or not retested():
                tc.turn("proposer", "challenge", "The program was revised. Retest your open question.", Script(ask), system_prompt=TEXT["proposer"])
            tc.log.once("challenge:retest:1", lambda: (_append_once(tc, questions.RETEST, of=shown["run"]["name"], run=retested()[0]["run"]["name"],
                                                                     met=bool(retested()[0].get("met"))), {"met": bool(retested()[0].get("met"))})[1])
    tc.log.once("challenge:finish", lambda: (_append_once(tc, questions.FINISH, reason="no further question"), {"finished": True})[1])
    return {"bundle": final, "questions": [{"question": "q1", "trial": shown["run"]["name"], "sign": not shown.get("met")}], "revisions": revisions}


def _append_once(tc: TaskContext, kind: str, **fields: Any) -> None:
    """Append an event of ``kind`` for this task unless one is there (an effect taken again after a kill)."""
    if not any(event.get("kind") == kind and event.get("task") == tc.task for event in tc.log.read()):
        tc.log.append(kind, task=tc.task, **fields)


def curate(tc: TaskContext, final: Mapping[str, Any] | None) -> dict[str, Any]:
    """The stand-in round: after an unresolved task only the ingest and no release; otherwise one Curator turn, one gate
    run of the final program, and one provisional entry released."""
    tc.log.once("curate:ingest", lambda: {"programs": 0 if final is None else 1})
    if final is None:
        return {"release": None, "entries": []}
    ctx = tc.context("curator", "round")
    host = ctx.episodes
    start = _start(tc, int(tc.campaign.seeds["pool"][0]))

    def gate() -> None:
        host.formal(final, start, "frozen_check")

    while tc.turn_unfinished("curator", "round") or not host.runs("run:curator:"):
        tc.turn("curator", "round", TEXT["curate"], Script(gate), system_prompt=TEXT["curator"])
    return tc.log.once("curate:release", lambda: {"release": tc.index, "entries": [{"entry": f"e{tc.index}", "state": "provisional", "program": final["bundle_hash"]}]})


# ---------------------------------------------------------------------------------------------- the ports of a walk
@dataclasses.dataclass
class Bundles:
    """Relinking against the final library and the sources of a program, for a walk."""

    def relink(self, bundle: Mapping[str, Any], library: str | None) -> dict[str, Any]:
        label = f"{str(bundle['label']).split('-final')[0]}-final"
        return {**bundle, "label": label, "bundle_hash": hashlib.sha256(f"{bundle['bundle_hash']}|{library}".encode()).hexdigest()}

    def sources(self, bundle: Mapping[str, Any]) -> dict[str, Any]:
        program = "def run(env):\n    return grasp(env)\n\n\ndef grasp(env):\n    return {'ok': True}\n"
        return {"program": program, "kit": {}, "library": {}}


def walk_ports(*, episodes: Episodes, turns: Turns, frames_of: Callable[[str, Path], Any] | None = None) -> Any:
    """The machine's ports for a walk on CPU (tests): the stand-in stages, episodes, turns and frames."""
    from friday_one.episodes import Start
    from friday_one.machine import Ports

    class Frames:
        def permit(self, run: Any, steps: Any = None, *, look: bool = False) -> dict[str, Any]:
            return {"run": getattr(run, "name", None), "look": look}

    def task_context(machine: Any, k: int, task: str, log: Any, host: Any) -> TaskContext:
        from friday_one.task import task_dir

        return TaskContext(campaign=machine.campaign, task=task, index=k, dir=task_dir(machine.campaign, k), log=log, episodes=host, run_turn=turns,
                           frames_of=frames_of or (lambda role, place: Frames()), library_of=lambda role: None)

    return Ports(stages={"develop": develop, "challenge": challenge, "curate": curate}, episodes=episodes, make_start=lambda task, seed, scene: Start(task, seed, scene),
                 task_context=task_context, bundles=Bundles())
