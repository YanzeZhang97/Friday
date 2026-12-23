"""The ``challenge`` stage of one task (design §7 and §9; B §3.2 and §6): the Proposer's one conversation, its trials of the
frozen program, and the Actor's challenge revisions on a registered sign.

``run(tc, bundle)`` takes the task's frozen program (``bundle``: ``session_dir``, ``label``, ``bundle_hash``) and returns
``{"bundle": the program the task goes on with, "questions": [...], "revisions": n}``.

What it does, by today's rules and the registered counts (``campaign.json``: ``budgets.challenge``, ``quotas.proposer_question``):

* The Proposer's conversation is given its tools (:mod:`friday_one.tools_proposer`; ``look``, ``segment``, ``points``,
  ``measure`` on the frames it may see; ``lib_card``) and the frozen program's files in ``/work/program``; its role text
  carries the campaign's counts. The first message is a fixed template that holds the task's instruction and the counts,
  nothing else of the task. Turns follow, each told the readings that came since the last, ``while
  tc.turn_unfinished(role, stage) or not finished()``: until the Proposer finishes, its counts are used, its turns are
  used (``TurnsUsed``), or it makes no progress for the registered number of turns. Trials run inside its turns (by its
  tools) and between them (those a restart or a failed episode left).
* A trial whose valid reading shows a registered sign (``learning_cycle.counterexample_signs``) goes to the Actor's
  challenge turn (``stage_develop.run_challenge_turn(tc, k, run, verdict)``) under its neutral name, within the
  registered revisions. A revision is run from every start the version it revises has a valid run from, the failing ones
  first (``cycle_five.retest_of``; a start a revision not taken had no valid run from counts by the version before that),
  then from every protected start it holds no run from (:func:`protected_starts`: every start a program the task adopted met
  from, the ordinary start among them; written once a revision as
  ``protected_start``; the late revision too), as the Actor's verdict runs of its stage ``challenge-<k>``, and is taken
  when it shows no sign from any of them, every one valid (``protected_failed`` names a protected start it did not
  meet; today's rule for what a revision must show: ``cycle_core.judge_tests``,
  ``cycle_five_host.late_tested``). One that still shows a sign leaves the earlier program standing, and goes back to
  the Actor while a revision is left. Both are recorded: ``challenge_revision`` and ``retest_read``, which
  :func:`friday_one.questions.usefulness` counts, and the judgement step's outputs. A revision is recorded against the
  question whose trial's start it was handed and those of the runs the Actor's submission cites (``questions``,
  ``cites``: their failing trial runs; ``evidence``: what the Actor cited), whichever question was being walked; after
  its retests every failing trial of every question whose start was retested has a ``retest_read``. ``<q>:handled``
  says how each failing trial of ``q`` ended and how many revisions were recorded against ``q``. The revisions allowed
  (``budgets.challenge.revisions``) are of the stage, every question's together. A failing trial whose latest retest by
  the program the task goes on with met is not handed again; a question with no other failing trial asks for no revision.
* Every retest says whether the change its scene asks for came and what it therefore shows of the counterexample
  (:mod:`friday_one.retested`): the ``retest_read``, the revision's ``retests_that_tested`` and the stage's ``retested`` tell those tested
  again from those not, whatever an option decides, and no role is told of it.
* Under the option ``proposer.change_rule`` ``must_come`` a run counts for the program only when the change its scene asks for is on
  record as having come as asked (:func:`friday_one.retested.counts`). A retest without a sign of which that is not so is untested: it
  repairs no counterexample (its ``retest_read`` has ``met`` None), and a revision is taken only when enough of the failures it has to
  repair were asked again and met (``proposer.retest_minimum``). Those are the failures of the program in force, the one it would
  replace (``owed``, :func:`to_repair`); what a revision that was not taken met or failed from changes nothing of them. The rule of 1.0
  (``as_run``) asks for no failure repaired, only for no sign, and is as it was; all else is as by it: the signs that count, the starts
  a revision is run from, the starts protected. So of the same retests ``must_come`` takes no revision that ``as_run`` refuses.
* Under the option ``proposer.not_as_asked`` ``void`` a run whose change came and was not as asked is no evidence, for the program or
  against it, in a trial and in a retest alike: its signs are not read (``signs_not_read``), it repairs nothing and protects nothing.
  Its scene stays among the starts a revision is run from. By default its signs count, as in 1.0.
* Under the option ``proposer.revision_rule`` ``no_loss`` a revision is taken by what it changes of the program in force
  (:func:`_no_loss`): every retest valid, no start that program met lost, and one it failed from met. The failures it leaves are
  ``standing``: the next revision, while one is left, is handed the first of them, of the revision taken, and owes them all.
* Every effect is a step of the task's log, so that ``run`` called again after a kill goes on where it stopped: a run that
  ended is read from its step and never made again; a question is never asked twice. Steps of this stage a kill left
  open are closed by :func:`recover` (the machine's own recovery does the same and adopts the episodes).
"""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from friday_agent import cycle_five, learning_cycle, library, skill_instance, skill_package
from friday_one import host_changes, methods, questions, recovery, retested
from friday_one import proposer_texts as texts
from friday_one import tools_proposer as proposer
from friday_one.channel import ToolSet
from friday_one.coverage import RunRecord
from friday_one.task import TaskStop, TurnsUsed

STAGE = "challenge"
ROLE = "proposer"
ACTOR_STAGE = "challenge-{k}"  # the Actor's stage of the k-th challenge revision (``campaign.stage_tokens``)
PROGRAM_DIR = "program"
PROGRAM_SUFFIXES = (".py", ".json", ".md")
PROGRAM_MAX_BYTES = 2_000_000
FAILED_TRIAL_LIMIT = 3  # an episode of one trial that failed so often stops the task for the operator
PERCEPTION = ("look", "segment", "points", "measure")  # design §7
ACTIVITY = (questions.QUESTION, questions.REFUSED, questions.UNEXPRESSIBLE, questions.FINISH, questions.SCENE_CHECK)
REVISION = questions.REVISION  # "challenge_revision"
RETEST = questions.RETEST  # "retest_read"
HANDED_TO_THE_ACTOR = "handed_to_the_actor"  # {task, run, goes_to_the_actor: true}: a formal run a revision turn gives the Actor; written under ``evidence.handed_at`` ``run`` only
PROTECTED = "protected_start"  # a start the task's adopted programs met from: every later revision is retested from it

FIRST = """The task: "{instruction}"

The Actor's program for this task is frozen; its files are in /work/program, and `runs` lists the runs of it you hold.
Your part is to find where it would not do what the task asks. You may ask {questions} question(s) of it, each with at most
{trials} trial(s), and test one open question again {retests} time(s). `scene_ops` gives the scene operations, `scene_check`
tells you whether the Host can set a trial's scene up, and `propose` runs the trials and tells you how each was read.
`unexpressible` records a question the operations cannot set up. `finish` ends your part. /work/notes.md is yours to keep."""

AGAIN = """{told}Questions left: {questions}; retests of an open question left: {retests}. Propose, or `finish`."""
RESTARTED = "The Host restarted during your call `propose` (call {seq}). It completed the call: the question was registered and its trials were run.\n\n"


# ------------------------------------------------------------------------------ the frozen program
def identity(bundle: Mapping[str, Any] | None) -> str | None:
    """How a frozen program is named in the records: its bundle hash, else its label, else its session."""
    if not bundle:
        return None
    for key in ("bundle_hash", "label"):
        if bundle.get(key):
            return str(bundle[key])
    return Path(str(bundle.get("session_dir") or "")).name or None


def plain_bundle(bundle: Any) -> dict[str, Any] | None:
    """A frozen program as the log keeps it: ``session_dir``, ``label``, ``bundle_hash``."""
    if bundle is None:
        return None
    get = (lambda key: bundle.get(key)) if isinstance(bundle, Mapping) else (lambda key: getattr(bundle, key, None))
    return {"session_dir": None if get("session_dir") is None else str(get("session_dir")), "label": get("label"), "bundle_hash": get("bundle_hash")}


def program_files(bundle: Mapping[str, Any] | None) -> dict[str, str]:
    """The text files of a frozen program (``actor_out/`` of its session): what the Proposer reads it from."""
    out = Path(str((bundle or {}).get("session_dir") or "/nonexistent")) / "actor_out"
    told: dict[str, str] = {}
    size = 0
    for path in sorted(out.rglob("*")) if out.is_dir() else ():
        if path.is_file() and path.suffix in PROGRAM_SUFFIXES and size + path.stat().st_size <= PROGRAM_MAX_BYTES:
            told[path.relative_to(out).as_posix()] = path.read_text(encoding="utf-8", errors="replace")
            size += path.stat().st_size
    return told


def package_of(bundle: Mapping[str, Any] | None) -> tuple[str | None, Path | None]:
    """The library package a frozen program was assembled with, by its label and where the Host keeps it: the one its session's
    hand-over names. ``(None, None)`` for a program that was given none; the directory is None when it is not there."""
    session = Path(str((bundle or {}).get("session_dir") or "/nonexistent"))
    try:
        named = json.loads((session / "handover.json").read_text(encoding="utf-8")).get("package")
        label = str(named["label"]) if named else None
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        return None, None
    place = None if label is None else session.parent / "packages" / label
    return label, place if place is not None and place.is_dir() else None


def _declaration(bundle: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The skill model of a frozen program as the planner runs it: every skill it takes from the library (``{"shared": name}``)
    is the entry of that name in the package it was assembled with, wired as the program wires it
    (``skill_package.expand_declaration``). Where the package cannot be read, such a skill still stands under its name: no
    reader of the skills of a program is given a list without those of the library (Friday 1.0.1)."""
    text = program_files(bundle).get("skill_model.json")
    if not text:
        return None
    try:
        text = skill_package.expand_declaration(text, package_of(bundle)[1])[0]
    except ValueError:
        pass  # the program is frozen: what is wrong with the reference is told where a declaration is taken
    try:
        told = json.loads(text)
    except ValueError:
        return None
    if not isinstance(told, dict):
        return None
    if isinstance(told.get("skills"), list):
        told["skills"] = [{**skill, "name": skill[skill_package.SHARED]} if isinstance(skill, dict) and "name" not in skill and skill.get(skill_package.SHARED) else skill
                          for skill in told["skills"]]
    return told


def _skills(bundle: Mapping[str, Any] | None) -> list[str]:
    """The skills the planner can choose in a frozen program, its own and those of the library, by the names its runs record them under."""
    return [str(skill["name"]) for skill in (_declaration(bundle) or {}).get("skills") or () if isinstance(skill, Mapping) and skill.get("name")]


def origins(bundle: Mapping[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Where each skill of a frozen program comes from, for the record of what a question is about: ``{"from": "program"}``, or for
    one of the library its ``entry``, the ``version`` that ran (the identity the Curator's ledger keeps its rows under:
    ``library.implementation_sha256`` of the package without evidence; None when the package cannot be read), the ``package``,
    and the ``ports`` and ``parameters`` of its instance. A name stands for one of them: a program takes an entry once, and may
    give no skill of its own the name of an entry (``expand_declaration``). Told to no role."""
    label, package = package_of(bundle)
    try:
        listed = json.loads(program_files(bundle).get("skill_model.json") or "{}").get("skills") or ()
    except (ValueError, AttributeError):
        return {}
    taken = [skill[skill_package.SHARED] for skill in listed if isinstance(skill, Mapping) and isinstance(skill.get(skill_package.SHARED), str)]
    versions: dict[str, str] = {}
    if taken and package is not None:
        from friday_one.curation.lift import evidence_free

        with evidence_free(package) as plain:
            for name in taken:
                try:
                    versions[name] = library.implementation_sha256(plain, name)
                except (ValueError, KeyError, OSError):
                    pass
    wired = {str(skill.get("name")): skill.get(skill_instance.WIRED) for skill in (_declaration(bundle) or {}).get("skills") or () if isinstance(skill, Mapping)}
    found: dict[str, dict[str, Any]] = {}
    for skill in listed:
        if not isinstance(skill, Mapping):
            continue
        name = skill.get(skill_package.SHARED)
        if name in taken:
            found[name] = {"from": "library", "entry": name, "version": versions.get(name), "package": label, **({key: dict(value) for key, value in wired[name].items()} if wired.get(name) else {})}
        elif skill.get("name"):
            found[str(skill["name"])] = {"from": "program"}
    return found


# ------------------------------------------------------------------------------ what the log says
def prefix(tc: Any) -> str:
    return f"{tc.T}:{STAGE}:"


def _done(tc: Any, sid: str) -> dict[str, Any] | None:
    return tc.log.state().outputs(sid)


def judged(tc: Any) -> list[tuple[str, dict[str, Any]]]:
    """The judged revisions of this stage, in the order judged: ``(step id, outputs)``."""
    return [(sid, outputs) for sid, outputs in tc.log.state().done_with(prefix(tc)) if sid.endswith(":judged")]


def current_bundle(tc: Any, given: Any) -> dict[str, Any] | None:
    """The program the task goes on with: the last revision taken in this stage, else the one the stage was given."""
    taken = [outputs["bundle"] for _sid, outputs in judged(tc) if outputs.get("passed")]
    return taken[-1] if taken else plain_bundle(given)


def unhandled(tc: Any) -> list[str]:
    """The questions whose trials showed a registered sign the stage has not gone on with yet (no ``<q>:handled``)."""
    state = tc.log.state()
    return [item["question"] for item in questions.fold(tc.log.read(), tc.task).questions if _failing(item) and state.outputs(f"{prefix(tc)}{item['question']}:handled") is None]


def _bundle_named(tc: Any, given: Any, name: Any) -> dict[str, Any] | None:
    """The frozen program the records name ``name``: the one the stage was given, or a revision judged in it."""
    if identity(plain_bundle(given)) == name:
        return plain_bundle(given)
    found = next((outputs["bundle"] for _sid, outputs in judged(tc) if identity(outputs.get("bundle")) == name), None)
    return found if found is not None else current_bundle(tc, given)


def _append_once(tc: Any, kind: str, key: str, **fields: Any) -> None:
    """An event the stage writes once whatever restarts come between it and the end of its step."""
    if not any(event.get("kind") == kind and event.get("key") == key for event in tc.log.read()):
        tc.log.append(kind, key=key, **fields)


def idle_turns(tc: Any) -> int:
    """The Proposer's last done turns in a row in which no call of a Host tool changed state (the one rule of the three
    stages, :meth:`friday_one.task.TaskContext.turns_without_progress`; a query is no progress)."""
    return int(tc.turns_without_progress(ROLE, STAGE))


def recover(tc: Any) -> list[str]:
    """Close as interrupted what a kill left open of this stage: its CPU steps (done again) and the Proposer's and the
    Actor's turns of it (taken again: resumed or started afresh), as the machine's recovery does (B §3.3). An episode step
    is the machine's to adopt or mark, and is left as it is."""
    closed = []
    for sid in list(tc.log.state().open):
        step = tc.log.state().steps[sid]
        if step.kind == "cpu" and sid.startswith(prefix(tc)):
            tc.log.interrupt(sid, how="redo")
        elif step.kind == "turn" and (sid.startswith(f"turn:{ROLE}:{STAGE}:") or sid.startswith(f"turn:actor:{STAGE}")):
            tc.log.interrupt(sid, how="turn_died")
        else:
            continue
        closed.append(sid)
    return closed


# ------------------------------------------------------------------------------ the Proposer's bench
def trial_starts(campaign: Any) -> dict[str, int]:
    """The development starts a trial may begin from, by name: the registered trial seeds."""
    seeds = list(campaign.seeds.get("trials") or ()) or [campaign.seeds["first"], campaign.seeds["ordinary"]]
    return {f"start-{int(seed)}": int(seed) for seed in seeds}


def quotas(campaign: Any) -> dict[str, int]:
    return proposer.campaign_quotas(campaign)


def make_start(tc: Any) -> Callable[[str, int, Any], Any]:
    """The machine's ``make_start`` (its episodes carry it), so that a start is the one its guard holds a record of."""
    made = getattr(tc.episodes, "make_start", None)
    if callable(made):
        return made
    from friday_one.episodes import Start

    return lambda task, seed, scene: Start(task, int(seed), scene=None if scene is None else tuple(scene))


def _scene_word(start: Mapping[str, Any] | None) -> str:
    start = start or {}
    scene = start.get("scene")
    return f"start-{start.get('seed')}" if not scene else str(list(scene)[-1])


def held_runs(tc: Any) -> list[RunRecord]:
    """The formal runs of this task the Proposer holds beside its trials, with their registered verdicts: the Actor's
    verdict runs (its first program's and its revisions'), the run from the ordinary start. Read from the task's log
    (``run:`` steps of the machine's episodes, and this stage's retest steps); from the episodes' index when the log
    has no such step."""
    found: dict[str, RunRecord] = {}
    for sid, outputs in tc.log.state().done_with("run:"):
        record = outputs.get("run") or {}
        if sid.startswith("run:proposer:") or not outputs.get("formal") or not outputs.get("valid") or not record.get("name"):
            continue
        verdict = outputs.get("verdict") or {}
        words = verdict.get("principles") or {}
        kind = ("first" if sid.startswith("run:actor:develop:") else "ordinary" if sid.startswith("run:host:ordinary:")
                else "revision" if re.match(r"run:host:(challenge|late)-\d+:", sid) or sid.startswith("run:actor:") else "run")
        found[record["name"]] = RunRecord(name=record["name"], task=tc.task, kind=kind, program=outputs.get("bundle_hash"), scene=_scene_word(outputs.get("start")),
                                          public=Path(record["directory"]) if record.get("directory") else None,
                                          verdict={"valid": True, "completed": verdict.get("completed"), "principle_1": words.get("principle_1"),
                                                   "principle_2": words.get("principle_2")})
    for _sid, outputs in judged(tc):
        for told in outputs.get("runs") or ():
            if told.get("valid") and told.get("run") not in found:
                words = told.get("principles") or {}
                found[told["run"]] = RunRecord(name=told["run"], task=tc.task, kind="revision", program=identity(outputs.get("bundle")),
                                               scene=_scene_word({"seed": told.get("seed"), "scene": None if told["cases"] == "start" else [told["cases"], told["case"]]}),
                                               public=Path(told["directory"]) if told.get("directory") else None,
                                               verdict={"valid": True, "completed": told.get("completed"), "principle_1": words.get("principle_1"),
                                                        "principle_2": words.get("principle_2")})
    if not tc.log.state().done_with("run:"):
        trials = {read.get("run") for item in questions.fold(tc.log.read(), tc.task).questions for read in item["readings"].values()}
        index = getattr(tc.episodes, "index", None)
        root = Path(getattr(tc.episodes, "run_root", None) or "/nonexistent")
        for line in index() if callable(index) else ():
            name = str(line.get("run"))
            if line.get("entry") == "episode" and line.get("task") == tc.task and line.get("class") == "formal" and line.get("valid") and name not in trials | set(found):
                found[name] = RunRecord(name=name, task=tc.task, kind="run", scene=_scene_word(line.get("start")), public=root / "public" / name)
    return list(found.values())


def _earlier_events(tc: Any) -> list[dict[str, Any]]:
    from friday_one.events import EventLog

    told: list[dict[str, Any]] = []
    for number in range(1, int(tc.index)):
        path = Path(tc.campaign.dir) / "tasks" / f"T{number}" / "events.jsonl"
        if path.is_file():
            told += EventLog(path).read()
    return told


def bench_of(tc: Any, given: Any, *, scene_world: Any = None, operations: Any = None) -> proposer.Bench:
    """The Proposer's bench: the registered counts and starts, the scene world (made when first needed), the frozen program
    the trials run now, the runs it holds, this campaign's earlier tasks."""
    starts = trial_starts(tc.campaign)
    if scene_world is None:
        suite, number = tc.task.split("/")
        scene_world = proposer.real_scene_world(starts, suite=suite, task_id=int(number))
    bench: proposer.Bench

    def now() -> dict[str, Any] | None:
        return current_bundle(tc, given)  # the program after the last revision taken

    def made_operations() -> learning_cycle.Operations:
        if operations is not None:
            return operations() if callable(operations) else operations
        return proposer.operations_of(bench.world(), list(starts))

    bench = proposer.Bench(
        operations=made_operations, starts=starts, skills=lambda: _skills(now()), origins=lambda: origins(now()), bundle=now, program=lambda: identity(now()),
        source=lambda: program_files(now()).get("program.py"), declaration=lambda: _declaration(now()), runs=lambda: held_runs(tc),
        earlier_tasks=tuple(tc.campaign.tasks[: int(tc.index) - 1]), earlier_events=lambda: _earlier_events(tc), scene_world=scene_world,
        quotas=quotas(tc.campaign), inline_wait_s=float(tc.campaign.inline_wait_s), instruction=tc.instruction, step_prefix=prefix(tc),
        make_start=make_start(tc), methods=tc.campaign, hold=lambda: unhandled(tc), version_of=lambda name: _version(tc, given, name),
        motions=lambda: _motions(tc, given),
    )
    return bench


def _motions(tc: Any, given: Any) -> list[Path]:
    """The Host's records of the valid runs of the program as it stands in which the Host changed nothing: what its motion is read from
    when a trial asks for a change (:func:`friday_one.host_changes.near`)."""
    root = Path(getattr(tc.episodes, "run_root", None) or "/nonexistent") / "host_only"
    places = [root / str(run["run"]) for run in runs_of_version(tc, current_bundle(tc, given), given)]
    return [place for place in dict.fromkeys(places) if place.is_dir() and not host_changes.made(SimpleNamespace(host_dir=place))]


def _version(tc: Any, given: Any, name: Any) -> tuple[str | None, dict[str, Any] | None, str | None, Any] | None:
    """What ran of the program the records name ``name`` (the one the stage was given, a revision judged in it, or another
    frozen program of the task's runs): its source, assembled with the package it was given; its skill model; its own
    ``program.py``; and the whole as the ledger reads a program that ran (:func:`friday_one.submissions.formal_run`: with its
    monitor and the framework of its hand-over; None for one without a declaration, which has no claim). None when its files are
    not on record."""
    from friday_one import submissions

    named = [plain_bundle(given), *[outputs.get("bundle") for _sid, outputs in judged(tc)]]
    bundle = next((one for one in named if one and identity(one) == name), None)
    if bundle is None:
        root = Path(getattr(tc.episodes, "run_root", None) or "/nonexistent") / "host_only" / "dev"
        label = next((event.get("label") for event in reversed(tc.log.read()) if event.get("kind") == "actor_submission" and event.get("bundle_hash") == name), None)
        bundle = None if not label else {"session_dir": str(root / str(label))}
    files = program_files(bundle)
    if not files:
        return None
    assembled = Path(str(bundle["session_dir"])) / "assembled" / "program.py"
    own = files.get("program.py")
    ran = submissions.formal_run(str(name), "", bundle["session_dir"]) if {submissions.PROGRAM, submissions.MODEL} <= files.keys() else None
    return (assembled.read_text(encoding="utf-8", errors="replace") if assembled.is_file() else own), _declaration(bundle), own, ran


def toolset(tc: Any, ctx: Any) -> ToolSet:
    """The Proposer's tools (design §7): its own, ``look``, ``segment``, ``points``, ``measure`` on the frames it may see, and
    ``lib_card`` when the task has a library. Its observation queries: the registered count a question, for each question
    of the task, in one budget of the conversation; the retest of an open question draws on it and adds none, as its
    tokens do."""
    from friday_one import tools_perception
    from friday_one.curation.view import LibraryView, register_library_tools

    observations = int(tc.campaign.quotas["proposer_question"]["observation_queries"]) * int(tc.campaign.budgets["challenge"]["questions"])
    tools = ToolSet({tools_perception.OBSERVATION_BUDGET: observations})
    proposer.register(tools, ctx)
    tools_perception.register(tools, ctx, names=PERCEPTION)
    if isinstance(ctx.library, LibraryView):
        every = ToolSet()
        register_library_tools(every, ctx)
        card = every.tool("lib_card")
        tools.register(card.name, card.description, card.input_schema, card.handler, quota=card.quota, charge=card.charge, concurrent=card.concurrent,
                       annotations=card.annotations)
    return tools


def _permit(tc: Any, ctx: Any) -> None:
    """The frames of the runs the Proposer holds beside its trials (the look, and its trials, are permitted where they are made)."""
    frames = ctx.frames
    if frames is None or not hasattr(frames, "permit"):
        return
    for run in held_runs(tc):
        if run.public is not None:
            try:
                frames.permit(SimpleNamespace(name=run.name, directory=Path(run.public)))
            except (ValueError, OSError):
                pass  # a run without a public record has no frames to give


def _copy_program(tc: Any, ctx: Any, bundle: Mapping[str, Any] | None) -> dict[str, Any]:
    """The frozen program's files in the Proposer's ``/work/program``, replaced when the program changed."""
    target = Path(ctx.work) / PROGRAM_DIR
    files = program_files(bundle)

    def copy() -> dict[str, Any]:
        if target.exists():
            shutil.rmtree(target)
        for name, text in files.items():
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            (target / name).write_text(text, encoding="utf-8")
        return {"program": identity(bundle), "files": sorted(files)}

    told = tc.log.once(f"{prefix(tc)}program:{identity(bundle)}", copy, program=identity(bundle))
    if files and not target.is_dir():  # a workspace emptied since: the same files again
        copy()
    return told


# ------------------------------------------------------------------------------ the dossier and the messages
def dossier(tc: Any, stage: str = STAGE) -> str:
    """``case.md`` of a fresh start of the Proposer's conversation: the task, what is left, its questions and their readings,
    the program it questions and its revisions, the runs it holds. Its own words are its own; nothing of the simulator."""
    book = questions.fold(tc.log.read(), tc.task)
    counts = quotas(tc.campaign)
    turns_left = max(0, tc.campaign.turns_allowed(ROLE) - tc.turns_used(ROLE))
    lines = [f"# Task {tc.index} of {len(tc.campaign.tasks)}: \"{tc.instruction}\"", "", f"Stage: {stage}. You are the Proposer. Turns left in this task: {turns_left}.", "",
             "## Left", "", f"- questions: {max(0, counts['questions'] - book.asked)} of {counts['questions']}",
             f"- retests of an open question: {max(0, counts['retests'] - book.retests)} of {counts['retests']}",
             f"- scene checks of your next proposal: {max(0, counts['scene_checks'] - book.scene_checks.get(book.slot, 0))} of {counts['scene_checks']}", ""]
    lines += ["## The program", "", "Its files are in /work/program."]
    for _sid, outputs in judged(tc):
        lines.append(f"- revised after a trial of {outputs.get('question')}: "
                     + ("taken, the trials now run it" if outputs.get("passed") else "not taken: the earlier program stands"))
    lines += ["", "## Your questions", ""]
    if not book.questions and not book.unexpressible:
        lines.append("None yet.")
    for item in book.questions:
        lines.append(f"- {item['question']}" + (f" (a retest of {item['retest_of']})" if item.get("retest_of") else "") + f": {json.dumps(item.get('text'), ensure_ascii=False)}"
                     + ("; spent without a run" if item.get("spent") else f"; open: {'yes' if book.is_open(item) else 'no'}"))
        for trial in item.get("trials") or ():
            read = item["readings"].get(trial["neutral"])
            reading = (read or {}).get("reading") or {}
            told = ("not read yet" if read is None else "not valid" if not read.get("valid") else
                    f"run {read.get('run')}, completed {read.get('completed')}, signs {reading.get('signs')}, prediction held {reading.get('prediction_held')}")
            lines.append(f"  - trial {trial['name']} ({trial['neutral']}): {told}")
    for entry in book.unexpressible:
        lines.append(f"- not expressible: {json.dumps(entry.get('question'), ensure_ascii=False)}")
    held = [run.name for run in held_runs(tc)]
    lines += ["", "## Runs you hold beside your trials", "", ", ".join(held) if held else "None.", "",
              "Your notes: /work/notes.md. `runs` and `run_view` read every run you hold; `history` this campaign's questions."]
    return "\n".join(lines) + "\n"


def _message(tc: Any, ctx: Any, n: int) -> dict[str, Any]:
    """The text of the Proposer's turn ``n``, recorded before the turn (so a turn taken again is told the same)."""
    def compose() -> dict[str, Any]:
        counts, book = quotas(tc.campaign), questions.fold(tc.log.read(), tc.task)
        if n == 1:
            more = [texts.POOLED_ROLE.format(total=counts["trials_in_all"], questions=counts["questions"], trials=counts["trials"])] if counts.get("trials_in_all") else []
            more += [texts.PACED_FIRST] if methods.value(tc.campaign, "proposer.pacing") == "after_repair" else []
            return {"message": "\n".join([FIRST.format(instruction=tc.instruction, questions=counts["questions"], trials=counts["trials"], retests=counts["retests"]), *more]),
                    "neutrals": [], "revisions": []}
        before = {sid for _id, outputs in tc.log.state().done_with(f"{prefix(tc)}message:") for sid in outputs.get("revisions") or ()}
        readings = proposer.untold_readings(ctx)
        names = {(str(item.get("label")), str(trial["neutral"])): f"`{trial['name']}` ({item['question']})" for item in book.questions for trial in item.get("trials") or ()}
        lines, ids = [], []
        for sid, outputs in judged(tc):
            if sid not in before:
                ids.append(sid)
                stands = [names.get(_key(test), f"`{test['handed']}`") for test in outputs.get("runs") or () if test["valid"] and test["signs"]] if outputs.get("passed") else []
                said = (texts.TAKEN_WITH_STANDING.format(trials=", ".join(stands)) if stands else "showed no sign from any start it was run from and is the program the trials now run (/work/program)." if outputs.get("passed")
                        else texts.NOTHING_SHOWN if outputs.get("nothing_shown") else texts.TOO_FEW_TESTED if outputs.get("short") and not outputs.get("still")
                        else "still showed a sign, and the program you question is unchanged.")
                named = [names[str(test["cases"]), str(test["case"])] for test in outputs.get("runs") or () if test.get("untested")]
                lines.append(" ".join([f"After the reading of {outputs.get('question')}, the program was revised; the revision {said}",
                                       *([texts.CHANGE_NOT_IN_RETEST.format(trials=", ".join(named))] if named else [])]))
        told = ""
        if readings:
            told += "Readings since your last turn:\n" + json.dumps([text for _neutral, text in readings], indent=1, ensure_ascii=False) + "\n\n"
        if lines:
            told += "\n".join(lines) + "\n\n"
        return {"message": AGAIN.format(told=told, questions=max(0, counts["questions"] - book.asked), retests=max(0, counts["retests"] - book.retests)),
                "neutrals": [neutral for neutral, _text in readings], "revisions": ids}

    told = tc.log.once(f"{prefix(tc)}message:{n}", compose, n=n)
    proposer.mark_told(ctx, told.get("neutrals") or ())
    return told


def _restarted(tc: Any, ctx: Any, n: int) -> str:
    """What the Proposer's turn ``n``, taken again after a kill, is told before its message: that its cut ``propose`` was
    completed, with the readings of the questions that call registered (told to it or not: the result never reached it),
    and the readings of trials the restart ran. Recorded per attempt, so that a further restart tells the same; nothing is
    recorded when there is nothing to tell."""
    sid = f"turn:{ROLE}:{STAGE}:{n}"
    key = f"{prefix(tc)}restart:{n}:{getattr(tc.log.state().steps.get(sid), 'attempts', 0)}"
    cut = [call for call in (tc.cut_calls(ROLE, STAGE) if hasattr(tc, "cut_calls") else ()) if call["tool"] == "propose"]

    def gather() -> list[tuple[str, dict[str, Any]]]:
        asked: list[str] = []
        if cut:
            events = tc.log.read()
            starts = [i for i, event in enumerate(events) if event.get("kind") == "turn_calls_from" and event.get("step") == sid]
            for event in events[starts[-1] + 1:] if starts else ():
                if event.get("kind") in ("step_interrupted", "orchestrator_started", "log_repaired"):
                    break  # the attempt ends where the restart begins
                if event.get("kind") == questions.QUESTION:
                    asked.append(str(event.get("question")))
        found = dict(proposer.readings_of(ctx, asked)) if asked else {}
        found.update((neutral, text) for neutral, text in proposer.untold_readings(ctx) if neutral not in found)
        return list(found.items())

    if tc.log.state().steps.get(key) is None and not gather():
        return ""

    def compose() -> dict[str, Any]:
        readings = gather()
        head = RESTARTED.format(seq=cut[-1]["seq"]) if cut else ""
        return {"text": head + "Readings since your last turn:\n" + json.dumps([text for _neutral, text in readings], indent=1, ensure_ascii=False) + "\n\n",
                "neutrals": [neutral for neutral, _text in readings]}

    told = tc.log.once(key, compose, n=n)
    proposer.mark_told(ctx, told.get("neutrals") or ())
    return str(told.get("text") or "")


# ------------------------------------------------------------------------------ trials between turns
def _settle_trials(tc: Any, ctx: Any) -> None:
    """The trials in flight are waited for; those a restart or a failed episode left are run, here and now. A run the
    Host's episodes refused, or a trial whose episode failed again and again, stops the task for the operator."""
    proposer.wait_trials(ctx)
    for _ in range(FAILED_TRIAL_LIMIT + 1):
        book = questions.fold(tc.log.read(), tc.task)
        if not book.pending():
            return
        for item, trial in book.pending():
            read = recovery.acknowledged_at(tc, f"trial {trial['neutral']} of {item['question']}")  # the operator read why the earlier ones failed
            failed = [event for event in tc.log.read() if event.get("kind") == questions.TRIAL_FAILED and event.get("question") == item["question"]
                      and event.get("neutral") == trial["neutral"] and (read is None or float(event.get("time") or 0.0) > read)]
            if failed and failed[-1].get("refused"):
                raise TaskStop(f"the Host's episodes refused the run of trial {trial['neutral']} of {item['question']}: {failed[-1]['refused']}")
            if len(failed) >= FAILED_TRIAL_LIMIT:
                raise TaskStop(f"the episode of trial {trial['neutral']} of {item['question']} failed {len(failed)} times: the operator reads proposer/host")
        if tc.stop_requested():
            raise TaskStop("a stop was asked for", hold=True)
        proposer.run_pending(ctx)


# ------------------------------------------------------------------------------ the challenge revisions
def _trial_outputs(read: Mapping[str, Any]) -> dict[str, Any]:
    answers = read.get("answers") or {}
    return {"run": read.get("run"), "directory": read.get("public"), "host_dir": read.get("host"), "valid": bool(read.get("valid")), "completed": read.get("completed"),
            "principles": {f"principle_{key}": value for key, value in answers.items()}}


def _handed(tc: Any, name: str, outputs: Mapping[str, Any], seed: int, scene: tuple[str, str] | None) -> tuple[Any, Any]:
    """A run as the Actor's challenge turn is given it: under ``name`` (a trial's neutral name; never the Proposer's words),
    its public record, its start, and its registered verdict."""
    from friday_one.episodes import Run, Verdict

    run = Run(name=str(name), directory=Path(str(outputs["directory"])), host_dir=Path(str(outputs.get("host_dir") or "/nonexistent")),
              purpose=proposer.TRIAL_PURPOSE, start=make_start(tc)(tc.task, int(seed), scene), valid=True, summary=None)
    return run, Verdict(valid=True, completed=bool(outputs.get("completed")), principles=dict(outputs.get("principles") or {}))


def _seeds(tc: Any, book: questions.Book) -> dict[tuple[str, str], int]:
    starts = trial_starts(tc.campaign)
    return {(item["label"], trial["neutral"]): int(starts[trial["start"]]) for item in book.questions for trial in item.get("trials") or () if trial.get("start") in starts}


def _verdict_runs(tc: Any, bundle: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """The valid verdict runs of the Actor's first program from its registered start (the machine's ``run:actor:develop:``
    steps) of the program ``bundle``, as :func:`runs_of_version` lists runs; for a late revision the stage was given, the
    Host's retests of it (``run:host:late-<k>:``)."""
    told = []
    for sid, outputs in tc.log.state().done_with("run:"):
        if not (sid.startswith("run:actor:develop:") or re.match(r"run:host:late-\d+:", sid)):
            continue
        if outputs.get("formal") and outputs.get("counted") and outputs.get("bundle_hash") == (bundle or {}).get("bundle_hash"):
            record, verdict, seed = outputs["run"], outputs.get("verdict") or {}, int((outputs.get("start") or {}).get("seed"))
            signs, _rows = proposer.signs_of({"run": record["name"], "directory": record.get("directory"), "completed": verdict.get("completed"),
                                              "principles": verdict.get("principles") or {}})
            told.append({"run": record["name"], "handed": f"start-{seed}", "cases": "start", "case": str(seed), "signs": signs, "seed": seed})
    return told


def no_loss(tc: Any) -> bool:
    """The option ``proposer.revision_rule``: whether a revision is taken by what it changes of the program in force."""
    return methods.value(tc.campaign, "proposer.revision_rule") == "no_loss"


def must_come(tc: Any) -> bool:
    """The option ``proposer.change_rule``: whether a run counts for the program only when the change its scene asks for came as asked."""
    return methods.value(tc.campaign, "proposer.change_rule") == "must_come"


def voids(tc: Any) -> bool:
    """The option ``proposer.not_as_asked``: whether a run in another scene than the one asked for (``retested.ANOTHER_SCENE``) is no evidence at all."""
    return methods.value(tc.campaign, "proposer.not_as_asked") == "void"


def _asks_a_change(book: questions.Book) -> set[tuple[str, str]]:
    """The scenes that ask the Host for a change during the episode: ``(label of the cases, case)``."""
    return {(str(item.get("label")), str(trial["neutral"])) for item in book.questions for trial in item.get("trials") or () if trial.get("during")}


def _came(told: Mapping[str, Any]) -> dict[str, Any]:
    """The change of a run whose scene asks for one, as a protected start names it; ``told``: its record (a trial's reading or a retest)."""
    return {"change_made": told.get("change_made"), "change": retested.change_of(True, told)}


def _counted(tests: Sequence[Mapping[str, Any]], keys: Sequence[str]) -> list[dict[str, Any]]:
    """The valid retests of a revision as runs of it: the same runs under every option, so that the starts of the next retest set are
    the same. ``owed``: untested, from a start whose failure it had to repair. ``unread``: its signs were not read (:func:`voids`)."""
    return [{**{key: test[key] for key in keys}, **({"owed": True} if test.get("untested") and test.get("owed") else {}), **({"unread": True} if test.get("signs_not_read") else {})}
            for test in tests if test.get("valid")]


def runs_of_version(tc: Any, bundle: Mapping[str, Any] | None, given: Any, *, revision_runs: Sequence[Mapping[str, Any]] | None = None) -> list[dict[str, Any]]:
    """The valid runs of one version as ``cycle_five.retest_of`` reads them (``run``, ``handed``, ``cases``, ``case``,
    ``signs``; and ``seed``), oldest first: for the program the stage was given, its verdict runs from the registered start
    (when the log holds none: that start, on which it was frozen, as completed); for a revision, the runs it was retested
    by; then its trials in this stage."""
    keys = ("run", "handed", "cases", "case", "signs", "seed")
    told: list[dict[str, Any]] = []
    if revision_runs is not None:
        told += _counted(revision_runs, keys)
    elif identity(bundle) == identity(plain_bundle(given)):
        first = int(tc.campaign.seeds["first"])
        told += _verdict_runs(tc, bundle) or [{"run": "registered", "handed": f"start-{first}", "cases": "start", "case": str(first), "signs": [], "seed": first}]
    else:
        taken = next((outputs for _sid, outputs in judged(tc) if outputs.get("passed") and identity(outputs.get("bundle")) == identity(bundle)), None)
        told += _counted((taken or {}).get("runs") or (), keys)
    book = questions.fold(tc.log.read(), tc.task)
    seeds = _seeds(tc, book)
    for item in book.questions:
        for trial in item.get("trials") or ():
            read = item["readings"].get(trial["neutral"])
            if read and read.get("valid") and read.get("program") == identity(bundle):
                told.append({"run": read["run"], "handed": trial["neutral"], "cases": item["label"], "case": trial["neutral"],
                             "signs": list((read.get("reading") or {}).get("signs") or ()), "seed": seeds.get((item["label"], trial["neutral"])),
                             **({"unread": True} if (read.get("reading") or {}).get("signs_not_read") else {})})
    return told


def to_repair(tc: Any, given: Any) -> set[tuple[str, str]]:
    """The starts ``(label of the cases, case)`` whose failure the program in force leaves unrepaired: what a revision that would replace it has
    to repair, under the options that ask for a failure repaired (:func:`decision`). Of each start the newest run counts of the
    program in force, or, where that has none, of the program in force before it: it shows a sign, or it is a retest that did not
    test the failure (``owed``). No run of a revision that was not taken is among them."""
    in_force = [plain_bundle(given), *(outputs["bundle"] for _sid, outputs in judged(tc) if outputs.get("passed"))]
    newest = {_key(run): run for bundle in in_force for run in runs_of_version(tc, bundle, given)}
    return {start for start, run in newest.items() if run["signs"] or run.get("owed")}


def retest_context(tc: Any, stage: str) -> Any:
    """What the Host's retests of a revision in ``stage`` (``challenge-<k>``, ``late-<k>``) run through: the machine's
    episodes bound to the Host in that stage, and the task's log. They are the Host's runs (class ``retest``): no practice
    run, control step or verdict of the Actor's stage is used, and no frame of them is permitted to the Actor (its next
    turn is handed the run it names, by :func:`friday_one.stage_develop.run_challenge_turn`)."""
    bind = getattr(tc.episodes, "bind", None)
    return SimpleNamespace(episodes=bind("host", stage) if callable(bind) else tc.episodes, events=tc.log, task=tc.task, extra={"T": tc.T})


def _retest_run(tc: Any, host: Any, sid: str, bundle: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """One start of a revision's retest set, run by the Host in the revision's stage (:func:`retest_context`; the machine's
    guard holds the starts the Actor holds a record of, and the protected starts), by today's rule for every taken run:
    one more run when it is not valid. From a start of a seed other than the registered one, in a challenge stage (the
    ordinary start, protected), the run is a check of the frozen revision, as the ordinary run itself is: the episodes
    plan a development episode of a session only from its seed plan's start, a registered case, or a start whose record
    that session's Actor was handed."""
    from friday_one.episodes import EpisodeRefused
    from friday_one.machine import PURPOSE

    scene = None if item["cases"] == "start" else (str(item["cases"]), str(item["case"]))
    seed = int(item["seed"]) if item.get("seed") is not None else int(item["case"])
    start = make_start(tc)(tc.task, seed, scene)
    checked = scene is None and seed != int(tc.campaign.seeds["first"]) and str(getattr(host.episodes, "stage", "")).startswith("challenge-")
    purpose = PURPOSE["frozen"] if checked else proposer.TRIAL_PURPOSE
    asks = scene is not None and scene in _asks_a_change(questions.fold(tc.log.read(), tc.task))
    invalid: list[str] = []
    base = {"handed": item["handed"], "cases": item["cases"], "case": item["case"], "seed": seed, "failed_before": bool(item.get("failed")), "before": item.get("before"),
            **({"unread": True} if item.get("unread") else {})}
    for attempt in (1, 2):
        try:
            told = proposer.formal_episode(host, f"{sid}:run:{attempt}", bundle, start, purpose, task=tc.task, seed=seed,
                                           case=None if scene is None else list(scene), program=identity(bundle))
        except EpisodeRefused as error:
            raise TaskStop(f"the Host's episodes refused a retest run of a challenge revision ({sid}): {list(error.reasons)}") from None
        if told["valid"]:
            signs, rows = proposer.signs_of(told)
            changed: dict[str, Any] = {"change_made": None}
            if asks:
                signs, changed = proposer.signs_under_a_change(tc.campaign, told, signs, rows)
            return {**told, **base, "signs": signs, "invalid_runs": invalid, **changed, "change": retested.change_of(asks, changed)}
        invalid.append(told["run"])
    made = host_changes.made(SimpleNamespace(host_dir=told.get("host_dir")))
    return {"run": invalid[-1], "valid": False, **base, "signs": None, "invalid_runs": invalid, "change": retested.change_of(asks, {"change_made": made})}


# ------------------------------------------------------------------------------ the protected starts
def _step_signs(outputs: Mapping[str, Any]) -> list[str]:
    record, verdict = outputs.get("run") or {}, outputs.get("verdict") or {}
    return list(proposer.signs_of({"run": record.get("name"), "directory": record.get("directory"), "completed": verdict.get("completed"),
                                   "principles": verdict.get("principles") or {}})[0])


def adopted_programs(tc: Any, given: Any) -> list[str]:
    """The programs the task adopted, in order: the first program frozen, the late revision taken, the program the stage
    was given, and every challenge revision taken (by the identity the records name them by)."""
    state = tc.log.state()
    late = state.outputs("machine:late") or {}
    frozen = next((outputs.get("bundle_hash") for _sid, outputs in state.done_with("run:actor:develop:") if outputs.get("judgement") == "frozen"), None)
    found = [(state.outputs("machine:first_judged") or {}).get("bundle_hash") or frozen, identity(plain_bundle(late.get("revision"))) if late.get("taken") else None,
             identity(plain_bundle(given)), *[identity(outputs.get("bundle")) for _sid, outputs in judged(tc) if outputs.get("passed")]]
    return list(dict.fromkeys(name for name in found if name))


def marked(retests: Iterable[Mapping[str, Any]], *, strict: bool, void: bool) -> list[dict[str, Any]]:
    """The retests of a revision, each marked ``untested`` that is valid, shows no sign and counts for nothing
    (:func:`friday_one.retested.counts`; ``strict``: :func:`must_come`, ``void``: :func:`voids`)."""
    return [{**test, "untested": True} if test["valid"] and not test["signs"]
            and retested.counts(valid=True, signs=test["signs"], change=test["change"], strict=strict, void=void) is None else dict(test) for test in retests]


def decision(retests: Sequence[Mapping[str, Any]], *, owed: Collection[tuple[str, str]], failed: Sequence[tuple[str, str]] | None = None,
             minimum: str = "one_failure") -> dict[str, Any]:
    """What the retests of a revision decide. ``still``: the starts not valid or with a sign; ``lost``: those of them the version it
    revises had met; ``untested``: those marked so (:func:`marked`); ``nothing_shown``: no start shows a sign, one is untested, and none
    of the failures it had to repair was asked again; ``passed``: neither. ``owed``: the starts of those failures (:func:`to_repair`); not
    read where nothing is untested, so not under the rule of 1.0. ``failed`` (option ``proposer.revision_rule`` ``no_loss``): the starts
    the program in force failed from; then :func:`_no_loss` decides and what it says is in ``by_loss``.

    ``short``: the untested starts that keep it from being taken by ``minimum`` (option ``proposer.retest_minimum``): none beyond
    ``nothing_shown`` for ``one_failure``; those ``owed`` for ``every_failure``; all for ``every_start``. An untested start only ever
    keeps a revision from being taken."""
    still = [test["handed"] for test in retests if not test["valid"] or test["signs"]]
    lost = [test["handed"] for test in retests if (not test["valid"] or test["signs"]) and not test["failed_before"] and not test.get("unread")]
    unasked = [test["handed"] for test in retests if test.get("untested")]
    nothing_shown = bool(unasked) and not still and not any(_key(test) in owed and not test.get("untested") for test in retests)
    short = [test["handed"] for test in retests if test.get("untested") and (minimum == "every_start" or (minimum == "every_failure" and _key(test) in owed))]
    passed, by_loss = not still and not nothing_shown and not short, None
    if failed is not None:
        by_loss = _no_loss(retests, failed, owed)
        passed = by_loss.pop("passed") and not short
        nothing_shown = bool(unasked) and not still and not short and not passed  # no failure of the program in force was asked again and met
    return {"still": still, "lost": lost, "untested": unasked, "nothing_shown": nothing_shown, "short": short, "passed": passed, "by_loss": by_loss}


def protected_starts(tc: Any, given: Any) -> list[dict[str, Any]]:
    """Every start from which a program the task adopted had a valid run that shows no registered sign, read from the
    task's log: the registered start (the first program's verdict run), the ordinary start (its run there; the task's
    ordinary-start figure stays that run), the starts the late revision taken was retested from, the trial scenes the
    adopted programs met (their trials and the retests of the revisions taken). It only grows: an invalid run, a
    revision not taken or a later run never takes a start out. ``{cases, case, seed, run, program, start_kind, by,
    question}``, and for a scene that asks for a change ``change_made``: whether it came in ``run``, and ``change``: whether as asked
    (:func:`friday_one.retested.change_of`). ``start_kind``:
    ``registered`` or ``ordinary`` (the seed), ``late`` (another start a late retest met from), ``trial`` (a scene of the
    Proposer's); ``by`` the run that protected it first (``develop``, ``ordinary``, ``late-<k>``, ``challenge-<k>``,
    ``trial``). The same starts are protected under every ``proposer.change_rule``; a run whose signs were not read (:func:`voids`)
    protects none."""
    programs = adopted_programs(tc, given)
    first, ordinary = int(tc.campaign.seeds["first"]), int(tc.campaign.seeds["ordinary"])
    found: dict[tuple[str, str], dict[str, Any]] = {}

    def add(cases: Any, case: Any, seed: Any, run: Any, program: Any, kind: str, by: str, question: Any = None, **more: Any) -> None:
        found.setdefault((str(cases), str(case)), {"cases": str(cases), "case": str(case), "seed": None if seed is None else int(seed), "run": str(run),
                                                   "program": program, "start_kind": kind, "by": by, "question": question, **more})

    for sid, outputs in tc.log.state().done_with("run:"):
        by = re.match(r"run:(?:actor:(develop)|host:(ordinary|late-\d+|challenge-\d+)):", sid)
        start = outputs.get("start") or {}
        if by is None or start.get("scene") or not outputs.get("formal") or not outputs.get("valid") or outputs.get("bundle_hash") not in programs:
            continue
        if not _step_signs(outputs):
            seed, by = int(start.get("seed")), by.group(1) or by.group(2)
            add("start", seed, seed, (outputs.get("run") or {}).get("name"), outputs.get("bundle_hash"),
                "registered" if seed == first else "ordinary" if seed == ordinary else "late" if by.startswith("late") else "start", by)
    book = questions.fold(tc.log.read(), tc.task)
    seeds, of_label, asks = _seeds(tc, book), {str(item.get("label")): item["question"] for item in book.questions}, _asks_a_change(book)
    for item in book.questions:
        for trial in item.get("trials") or ():
            read = item["readings"].get(trial["neutral"]) or {}
            if read.get("valid") and not (read.get("reading") or {}).get("signs") and read.get("program") in programs and (read.get("reading") or {}).get("signs_not_read") is None:
                add(item["label"], trial["neutral"], seeds.get((item["label"], trial["neutral"])), read.get("run"), read.get("program"), "trial", "trial", item["question"],
                    **(_came({**(read.get("reading") or {}), **read}) if trial.get("during") else {}))
    for sid, outputs in judged(tc):
        if outputs.get("passed"):
            for test in outputs.get("runs") or ():
                if test.get("valid") and not test.get("signs") and test.get("cases") != "start" and test.get("signs_not_read") is None:
                    add(test["cases"], test["case"], test.get("seed"), test["run"], identity(outputs.get("bundle")), "trial",
                        ACTOR_STAGE.format(k=outputs.get("revision")), of_label.get(str(test["cases"])),
                        **(_came(test) if (str(test["cases"]), str(test["case"])) in asks else {}))
    return list(found.values())


def protect(tc: Any, given: Any) -> dict[str, Any]:
    """The protected starts now (:func:`protected_starts`), each written once to the task's log as ``protected_start``;
    called inside a step of the log, so that a restart reads the same set."""
    starts = protected_starts(tc, given)
    for start in starts:
        _append_once(tc, PROTECTED, f"protected:{start['cases']}:{start['case']}", task=tc.task, **start)
    return {"starts": starts}


def with_protected(plan: Sequence[Mapping[str, Any]], protected: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """A revision's retest set (``cycle_five.retest_of``) and, after it, every protected start it does not hold."""
    have = {(str(item["cases"]), str(item["case"])) for item in plan}
    extra = [{"handed": f"start-{start['seed']}" if start["cases"] == "start" else start["case"], "cases": start["cases"], "case": start["case"],
              "before": start["run"], "failed": False, "seed": start["seed"], "protected": start["start_kind"]}
             for start in protected if (str(start["cases"]), str(start["case"])) not in have]
    return [dict(item) for item in plan] + extra


def protected_failed(retests: Sequence[Mapping[str, Any]], protected: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The protected starts a revision's retest from was not valid (after its repeat) or showed a sign: it is not taken."""
    kinds = {(str(start["cases"]), str(start["case"])): start for start in protected}
    return [{"handed": test["handed"], "start_kind": kinds[key]["start_kind"], "run": test["run"], "valid": bool(test["valid"]), "signs": test["signs"]}
            for test in retests for key in [(str(test["cases"]), str(test["case"]))] if key in kinds and (not test["valid"] or test["signs"])]


def protected_reads(tc: Any, key: str, stage: str, revision: Any, bundle: Mapping[str, Any] | None, retests: Sequence[Mapping[str, Any]],
                    protected: Sequence[Mapping[str, Any]]) -> None:
    """A ``retest_read`` for every protected start that is no question's trial (``start_kind``: registered, ordinary,
    late) a revision was validly retested from (``question`` None, ``stage`` the revision's)."""
    kinds = {(str(start["cases"]), str(start["case"])): start for start in protected}
    for test in retests:
        start = kinds.get((str(test["cases"]), str(test["case"])))
        if start is not None and test["valid"] and start["start_kind"] != "trial":
            _append_once(tc, RETEST, f"{key}:of:{start['run']}", task=tc.task, of=start["run"], run=test["run"], met=not test["signs"], question=None,
                         start_kind=start["start_kind"], stage=stage, revision=revision, program=identity(bundle))


def _revised(result: Any) -> dict[str, Any]:
    """What the Actor's challenge turn gave (``stage_develop.run_challenge_turn``: ``{outcome, bundle, handed,
    code_changed, scope_changed, changed, ended_by}``): a frozen program or None, and whether code or a claim's scope
    changed, None when unknown (the version the trial ran was not found on record), written through as unknown."""
    told = dict(result) if isinstance(result, Mapping) else {}
    bundle = plain_bundle(told.get("bundle"))
    if bundle is None or identity(bundle) is None:
        bundle = None
    keep = {key: told.get(key) for key in ("outcome", "changed", "ended_by", "library_changed")}
    code, scope = told.get("code_changed"), told.get("scope_changed")
    return {"bundle": bundle, "code_changed": None if code is None else bool(code), "scope_changed": None if scope is None else bool(scope), **keep}


def _revision_turns(tc: Any) -> list[tuple[str, dict[str, Any]]]:
    """The Actor's challenge turns this stage took, made or not: ``({P}<question>:revision:<i>, outputs)``. Each used its
    number ``k`` (``stage_develop.run_challenge_turn`` refuses a number used twice)."""
    return [(sid, outputs) for sid, outputs in tc.log.state().done_with(prefix(tc)) if sid.count(":revision:") == 1 and sid.split(":revision:")[1].isdigit()]


def _made_revisions(tc: Any) -> list[tuple[str, dict[str, Any]]]:
    """The Actor's challenge turns of this stage that gave a revision."""
    return [(sid, outputs) for sid, outputs in _revision_turns(tc) if outputs.get("made")]


def _failing(item: Mapping[str, Any]) -> list[tuple[Mapping[str, Any], Mapping[str, Any]]]:
    """A question's trials whose valid reading shows a registered sign, with their readings, in the order proposed."""
    return [(trial, item["readings"][trial["neutral"]]) for trial in item.get("trials") or ()
            if (item["readings"].get(trial["neutral"]) or {}).get("valid") and ((item["readings"][trial["neutral"]].get("reading") or {}).get("signs"))]


def _cited_name(text: Any) -> str:
    """A run as the Actor's ``change.evidence`` names it: ``run:<name>@<step>``, ``run:<name>`` or ``<name>``."""
    name = str(text).strip()
    name = name[len("run:"):] if name.startswith("run:") else name
    return re.sub(r"@\d+$", "", name)


def _questions_of_runs(tc: Any, book: questions.Book) -> dict[str, str]:
    """The question each run of this stage bears on: a trial's neutral name and its run, and every retest run of a
    revision from a trial's start (the start's question)."""
    of_label = {str(item.get("label")): item["question"] for item in book.questions}
    told: dict[str, str] = {}
    for item in book.questions:
        for trial in item.get("trials") or ():
            told[str(trial["neutral"])] = item["question"]
            run = (item["readings"].get(trial["neutral"]) or {}).get("run")
            if run:
                told[str(run)] = item["question"]
    for _sid, outputs in judged(tc):
        for test in outputs.get("runs") or ():
            question = of_label.get(str(test.get("cases")))
            for name in [test.get("run"), *(test.get("invalid_runs") or ())]:
                if question is not None and name:
                    told.setdefault(str(name), question)
    return told


def _recorded_against(tc: Any, walked: str, handed: tuple[Any, ...], k: int, bundle: Mapping[str, Any] | None) -> dict[str, Any]:
    """What a revision is recorded against: the question whose trial's start it was handed, and the questions of the runs
    the Actor's submission of stage ``challenge-<k>`` cites (``change.evidence``, as it wrote it); ``cites``: the failing
    trial runs of those questions. The question walked when none is found."""
    book = questions.fold(tc.log.read(), tc.task)
    of_label = {str(item.get("label")): item["question"] for item in book.questions}
    of_run = _questions_of_runs(tc, book)
    scene = handed[3] if len(handed) > 3 else None
    handed_question = of_label.get(str(scene[0])) if scene else None
    stage = ACTOR_STAGE.format(k=k)
    submission = next((event for event in reversed(tc.log.read()) if event.get("kind") == "actor_submission" and event.get("stage") == stage
                       and event.get("bundle_hash") in (None, identity(bundle))), None)
    change = (submission or {}).get("change")
    evidence = [str(text) for text in (change.get("evidence") or ())] if isinstance(change, Mapping) else []
    found = [handed_question] + [of_run.get(_cited_name(text)) for text in evidence]
    against = list(dict.fromkeys(question for question in found if question is not None)) or [walked]
    cites = [str(read.get("run")) for item in book.questions if item["question"] in against for _trial, read in _failing(item)]
    return {"question": against[0], "questions": against, "cites": cites, "evidence": evidence,
            "handed": {"run": str(handed[0]), "question": handed_question, "case": None if not scene else str(scene[1])}}


def _retest_reads(tc: Any, sid: str, k: int, bundle: Mapping[str, Any] | None, retests: Sequence[Mapping[str, Any]]) -> None:
    """After a revision's retests: one ``retest_read`` for every failing trial of every question whose start was retested
    (``of`` the trial's run, ``question`` its own), whichever question the revision was handed."""
    book = questions.fold(tc.log.read(), tc.task)
    cases = {(str(item.get("label")), str(trial["neutral"])): (item["question"], str(read.get("run"))) for item in book.questions for trial, read in _failing(item)}
    for test in retests:
        found = cases.get((str(test["cases"]), str(test["case"])))
        if found is not None and test["valid"]:
            question, of = found
            _append_once(tc, RETEST, f"{sid}:of:{of}", task=tc.task, of=of, run=test["run"], met=None if test.get("untested") else not test["signs"], question=question,
                         revision=k, program=identity(bundle), change_made=test.get("change_made"), change=test["change"],
                         **{key: test[key] for key in ("after_the_change", "change_failed", "signs_not_read", "recovered_after_the_change") if key in test},
                         shows=retested.shows(valid=True, signs=test["signs"], change=test["change"]))


def _ended(tc: Any, item: Mapping[str, Any]) -> dict[str, Any]:
    """How a question's failing trials ended: the last retest of each (``met``, None when it was untested; its ``run``, the ``program`` and
    ``revision`` it retested, whether that revision was ``taken``; ``shows``: whether the failure was tested again in it,
    :mod:`friday_one.retested`), and how many revisions were recorded against it."""
    events = tc.log.read()
    revisions = [event for event in events if event.get("kind") == REVISION]
    taken = {event.get("revision"): bool(event.get("passed")) for event in revisions}
    ended = []
    for _trial, read in _failing(item):
        run = str(read.get("run"))
        last = next((event for event in reversed(events) if event.get("kind") == RETEST and event.get("of") == run), None)
        ended.append({"of": run, "met": None if last is None or last.get("met") is None else bool(last["met"]), "run": None if last is None else last.get("run"),
                      "program": None if last is None else last.get("program"), "revision": None if last is None else last.get("revision"),
                      "taken": None if last is None else taken.get(last.get("revision")), "shows": retested.NEVER if last is None else last.get("shows")})
    against = sum(1 for event in revisions if item["question"] in (event.get("questions") or [event.get("question")]))
    return {"revisions": against, "ended": ended}


def _settled(tc: Any, given: Any, run: str) -> bool:
    """Whether the program the task goes on with (:func:`current_bundle`) was retested from the scene of the failing trial run ``run``
    and its latest ``retest_read`` (a retest is read only when valid) is no failure: it met, or it was untested, and then no run
    of that program shows the sign and there is nothing of it to hand to the Actor."""
    current = identity(current_bundle(tc, given))
    events = tc.log.read()
    programs = {event.get("revision"): event.get("program") for event in events if event.get("kind") == REVISION}
    reads = [event for event in events if event.get("kind") == RETEST and event.get("of") == run
             and (event.get("program") or programs.get(event.get("revision"))) == current]
    return bool(reads) and reads[-1].get("met") is not False


def _others(tc: Any, given: Any, parent: Mapping[str, Any] | None, but: str) -> list[tuple[Any, ...]]:
    """The other failing trials of the program ``parent``, of every question, that the program the task goes on with has not
    settled (:func:`_settled`), each as :func:`_handed` takes it (option ``proposer.failures_account``); ``but``: the trial handed first."""
    book = questions.fold(tc.log.read(), tc.task)
    seeds = _seeds(tc, book)
    return [(trial["neutral"], _trial_outputs(read), seeds.get((item["label"], trial["neutral"]), int(tc.campaign.seeds["first"])), (str(item["label"]), str(trial["neutral"])))
            for item in book.questions for trial, read in _failing(item)
            if trial["neutral"] != but and read.get("program") == identity(parent) and not _settled(tc, given, str(read.get("run")))]


def _standing(tc: Any, given: Any) -> list[dict[str, Any]]:
    """The retests of the program in force, a revision taken under ``no_loss``, that show a sign still."""
    current = identity(current_bundle(tc, given))
    taken = next((outputs for _sid, outputs in reversed(judged(tc)) if outputs.get("passed") and identity(outputs.get("bundle")) == current), None)
    return [test for test in (taken or {}).get("runs") or () if test["valid"] and test["signs"]]


def _account(tc: Any, parent: Mapping[str, Any] | None, runs: Sequence[Any], *, full: bool) -> dict[str, Any] | None:
    """What the message that opens the Actor's turn (:func:`stage_develop.run_challenge_turn`) says of the runs handed. ``of_it``: they
    are runs of the last revision judged, which was not taken; without ``full`` that alone, None when they are not. ``full``
    (option ``proposer.revision_account``): for each run, what the Host itself changed in it (:mod:`friday_one.host_changes`);
    and, when the last revision was not taken, its stage and its retests' starts by what they showed. Nothing of the
    Proposer's is in it."""
    _sid, last = max(judged(tc), key=lambda item: int(item[1].get("revision") or 0), default=(None, None))
    refused = None
    if last is not None and not last.get("passed"):
        if not full:
            return {"of_it": True} if identity(parent) == identity(last.get("bundle")) else None
        named = lambda keep: [str(test["handed"]) for test in last["runs"] if keep(test)]  # noqa: E731
        refused = {**({"rule": last["rule"]} if last.get("rule") else {}), "stage": ACTOR_STAGE.format(k=last["revision"]), "of_it": identity(parent) == identity(last.get("bundle")), "n": len(last["runs"]),
                   "starts": {"no_sign": named(lambda test: test["valid"] and not test["signs"] and not test.get("untested")), "sign": named(lambda test: test["valid"] and test["signs"]),
                              "lost": named(lambda test: test["valid"] and test["signs"] and not test["failed_before"] and not test.get("unread")), "not_valid": named(lambda test: not test["valid"]),
                              "untested": named(lambda test: test.get("untested"))}}
    if not full:
        return None
    changed = {run.name: host_changes.told(run) for run in runs}
    return {"of_it": bool(refused and refused["of_it"]), "changed": {name: told for name, told in changed.items() if told is not None}, "refused": refused}


def _key(test: Mapping[str, Any]) -> tuple[str, str]:
    return str(test["cases"]), str(test["case"])


def _failed_from(runs: Sequence[Mapping[str, Any]]) -> list[tuple[str, str]]:
    """The starts whose newest run of ``runs`` (:func:`runs_of_version`) shows a sign."""
    return [(str(start["cases"]), str(start["case"])) for start in cycle_five.retest_of(runs) if start["failed"]]


def _no_loss(retests: Sequence[Mapping[str, Any]], failed: Sequence[tuple[str, str]], owed: Collection[tuple[str, str]]) -> dict[str, Any]:
    """The rule ``no_loss`` over a revision's retests: ``failed``, the starts the program in force failed from. ``gained``: of these,
    those the revision met (its question asked, :func:`marked`); ``lost``: every other start with a sign or without a valid run;
    ``standing``: the failures it leaves. ``passed``: every retest valid, none lost, one of ``failed`` without a sign, and one failure
    asked again and met: one gained, or one ``owed`` that a retest of the program in force had not tested. The last alone looks at what
    was untested, so that it only ever refuses."""
    clean = lambda test: bool(test["valid"]) and not test["signs"]  # noqa: E731
    gained = [test["handed"] for test in retests if _key(test) in failed and clean(test) and not test.get("untested")]
    lost = [test["handed"] for test in retests if _key(test) not in failed and not clean(test)]
    return {"gained": gained, "lost_of_the_program_in_force": lost, "standing": [test["handed"] for test in retests if _key(test) in failed and test["valid"] and test["signs"]],
            "passed": all(test["valid"] for test in retests) and not lost and any(_key(test) in failed and clean(test) for test in retests)
                      and (bool(gained) or any(_key(test) in owed and clean(test) and not test.get("untested") for test in retests))}


def _again(test: Mapping[str, Any]) -> tuple[Any, ...]:
    """A retest run that shows a sign, as :func:`_handed` takes it."""
    return (test["run"], test, int(test["seed"]), None if test["cases"] == "start" else (str(test["cases"]), str(test["case"])))


def _handle(tc: Any, given: Any, item: Mapping[str, Any], challenge_turn: Callable[..., Any]) -> None:
    """The signs of one question's trials: the Actor's challenge revisions, each with its retest set and its judgement."""
    P, q = prefix(tc), item["question"]
    if _done(tc, f"{P}{q}:handled") is not None:
        return
    limit = int(tc.campaign.budgets["challenge"]["revisions"])
    failing = _failing(item)
    # A failing trial whose latest retest by the program the task goes on with is valid and shows no sign (a revision
    # handed another question's start repaired it) is not handed again: with none left, no revision is asked for.
    unrepaired = [(one, other) for one, other in failing if not _settled(tc, given, str(other.get("run")))]
    if unrepaired:
        seeds = _seeds(tc, questions.fold(tc.log.read(), tc.task))
        trial, read = unrepaired[0]
        cites = [str(other.get("run")) for _trial, other in failing]
        handed = (trial["neutral"], _trial_outputs(read), seeds.get((item["label"], trial["neutral"]), int(tc.campaign.seeds["first"])), (str(item["label"]), str(trial["neutral"])))
        parent = _bundle_named(tc, given, read.get("program"))  # the program the trials ran, whatever was taken since
        parent_runs = runs_of_version(tc, parent, given)
        before = sum(1 for sid, _outputs in _revision_turns(tc) if not sid.startswith(f"{P}{q}:"))  # every turn taken used its k; questions in turn
        number = 0
        every = methods.value(tc.campaign, "proposer.failures_account") == "all"
        accounted, strict, void = methods.value(tc.campaign, "proposer.revision_account") == "full", must_come(tc), voids(tc)
        others = _others(tc, given, parent, trial["neutral"]) if every else []
        standing = _standing(tc, given) if no_loss(tc) else []
        if standing:  # the program in force is a revision that left failures: where the trial ran an earlier version, its own run of the scene is handed
            force = current_bundle(tc, given)
            own = None if read.get("program") == identity(force) else next((test for test in standing if _key(test) == (str(item["label"]), str(trial["neutral"]))), None)
            if own is not None:
                handed, parent, parent_runs = _again(own), force, runs_of_version(tc, force, given)
            if every and identity(parent) == identity(force):
                others = [*_others(tc, given, parent, trial["neutral"]), *(_again(test) for test in standing if test is not own)]
        while before + number < limit:
            number += 1
            k = before + number
            sid = f"{P}{q}:revision:{number}"
            run, verdict = _handed(tc, *handed)
            # Friday 1.0.1: under ``failures_account`` ``all`` the other failures of the same program go with it, by the Host's names.
            beside = [_handed(tc, *other) for other in others]
            # A run of a revision that was not taken is told as such; under ``revision_account`` ``full`` also why, and what the Host changed.
            account = _account(tc, parent, [run, *(other for other, _verdict in beside)], full=accounted)
            more = {**({"others": beside} if beside else {}), **({"account": account} if account is not None else {})}
            if methods.value(tc.campaign, "evidence.handed_at") == "run":
                # The runs this turn gives the Actor, from its start on: read by ``applicability.handed_runs`` alone, for what a planner is handed at a formal run.
                for name in (str(told["run"]) for _case, told, *_start in (handed, *others)):
                    _append_once(tc, HANDED_TO_THE_ACTOR, f"{sid}:{name}", task=tc.task, run=name, goes_to_the_actor=True)

            def turn(run: Any = run, verdict: Any = verdict, k: int = k, more: dict[str, Any] = more) -> dict[str, Any]:
                try:
                    result = challenge_turn(tc, k, run, verdict, **more)
                except TurnsUsed:  # the Actor's turns or its stage's tokens are used: no revision; a TaskStop passes
                    return {"made": False, "why": "the_actors_turns_are_used", "bundle": None, "code_changed": None, "scope_changed": None, "k": k, "handed": run.name}
                revised = _revised(result)
                return {"made": revised["bundle"] is not None, **revised, "k": k, "handed": run.name}

            revision = tc.log.once(sid, turn, k=k, handed=run.name, parent=identity(parent), **({"others": [other.name for other, _verdict in beside]} if beside else {}))
            if not revision.get("made"):
                break
            bundle = revision["bundle"]
            host = retest_context(tc, ACTOR_STAGE.format(k=k))
            known = {(str(test["cases"]), str(test["case"])): test for test in parent_runs}  # the newest run of a start, as retest_of counts it
            # Then every protected start the version it revises has no run from (the ordinary start, the starts a program taken met).
            protected = tc.log.once(f"{sid}:protected", lambda: protect(tc, given), k=k)["starts"]
            retests = marked([_retest_run(tc, host, f"{sid}:retest:{j}", bundle, {**known.get((str(test["cases"]), str(test["case"])), {}), **test})
                              for j, test in enumerate(with_protected(cycle_five.retest_of(parent_runs), protected), 1)], strict=strict, void=void)

            def judge(retests: Sequence[Mapping[str, Any]] = retests, revision: dict[str, Any] = revision, k: int = k, bundle: Any = bundle, sid: str = sid,
                      handed: tuple[Any, ...] = handed, protected: list[dict[str, Any]] = protected, beside: list[tuple[Any, Any]] = beside) -> dict[str, Any]:
                # Against the program in force, which is the version it revises or, after a revision not taken, the one before that.
                owed = to_repair(tc, given) if strict or void else set()
                retests = [{**test, **({"owed": True} if _key(test) in owed else {})} for test in retests]
                found = decision(retests, owed=owed, failed=_failed_from(runs_of_version(tc, current_bundle(tc, given), given)) if no_loss(tc) else None,
                                 minimum=methods.value(tc.campaign, "proposer.retest_minimum"))
                still, lost, unasked, nothing_shown, passed, by_loss = (found[key] for key in ("still", "lost", "untested", "nothing_shown", "passed", "by_loss"))
                # Recorded against what it was handed and what the Actor cites, not the question walked (the judgement's own
                # outputs, which the Proposer is told of, keep the question walked).
                against = _recorded_against(tc, q, handed, k, bundle)
                if beside:
                    against["handed"]["others"] = [other.name for other, _verdict in beside]
                failed = protected_failed(retests, protected)
                _append_once(tc, REVISION, sid, task=tc.task, revision=k, **against, code_changed=revision["code_changed"],
                             scope_changed=revision["scope_changed"], library_changed=revision.get("library_changed"), program=identity(bundle), passed=passed,
                             protected_failed=failed,
                             **({"rule": "no_loss", **by_loss} if by_loss is not None else {}),
                             changes_never_made=[test["run"] for test in retests if test["valid"] and test.get("change_made") is False],
                             retests_that_tested=retested.tests_of(retests))
                _retest_reads(tc, sid, k, bundle, retests)
                protected_reads(tc, sid, ACTOR_STAGE.format(k=k), k, bundle, retests, protected)
                return {"question": q, "revision": k, "bundle": bundle, "passed": passed, "still": still, "lost": lost, "cites": cites,
                        "code_changed": revision["code_changed"], "scope_changed": revision["scope_changed"], "runs": retests, "protected_failed": failed,
                        **({"untested": unasked, "nothing_shown": nothing_shown, "short": found["short"]} if strict or void else {}), **({"rule": "no_loss", **by_loss} if by_loss is not None else {}),
                        "what": "the revision was run from every start the version it revises has a valid run from, the failing ones first, and from every "
                                "protected start; " + ("it met a start the program in force failed from, lost none that program met, and is taken; the failures it leaves stand" if passed and still else
                                                       "it shows no sign from any of them and is taken" if passed else
                                                       "a protected start was not met: the earlier program stands" if failed else
                                                       "no retest from a start that had failed is on record as having had its change as asked: nothing "
                                                       "shows the failure repaired, and the earlier program stands" if nothing_shown else
                                                       "too few of its retests tested it, and the earlier program stands" if not still else
                                                       "it still shows a sign, and the earlier program stands")}

            decided = tc.log.once(f"{sid}:judged", judge, k=k)
            again = [test for test in decided["runs"] if test["valid"] and test["signs"]]
            if not again:
                break  # taken by the rule of 1.0, or no valid run shows the sign again: nothing to hand back
            handed, others = _again(again[0]), [_again(test) for test in again[1:]] if every else []
            # A start counts by its newest valid run. One this revision had no valid run from keeps the run of the version before it: the
            # next revision, too, is run from every start a counterexample was seen from.
            parent, parent_runs = bundle, [*parent_runs, *runs_of_version(tc, bundle, given, revision_runs=decided["runs"])]
    tc.log.once(f"{P}{q}:handled", lambda: {"question": q, "failing": [str(read.get("run")) for _trial, read in failing], **_ended(tc, item)}, question=q)


def _handle_signs(tc: Any, given: Any, challenge_turn: Callable[..., Any]) -> None:
    book = questions.fold(tc.log.read(), tc.task)
    pending = {item["question"] for item, _trial in book.pending()}
    for item in book.questions:
        if item["question"] not in pending:
            _handle(tc, given, item, challenge_turn)


def _challenge_turn() -> Callable[..., Any]:
    from friday_one import stage_develop  # track F: the Actor's challenge turn

    return stage_develop.run_challenge_turn


# ------------------------------------------------------------------------------ the stage
def _summary(tc: Any) -> list[dict[str, Any]]:
    book = questions.fold(tc.log.read(), tc.task)
    told = []
    for item in book.questions:
        trials = []
        for trial in item.get("trials") or ():
            read = item["readings"].get(trial["neutral"]) or {}
            reading = read.get("reading") or {}
            trials.append({"neutral": trial["neutral"], "run": read.get("run"), "valid": read.get("valid"), "signs": reading.get("signs"), "question_open": reading.get("question_open")})
        told.append({"question": item["question"], "retest_of": item.get("retest_of"), "trials": trials, "open": book.is_open(item),
                     **({"spent": item["spent"]} if item.get("spent") else {})})
    return told


def ended(tc: Any) -> str | None:
    """Why the Proposer's part is over, or None: it finished, its counts are used, or it made no progress for the
    registered number of turns in a row."""
    book = questions.fold(tc.log.read(), tc.task)
    counts = quotas(tc.campaign)
    if book.finished is not None:
        return "finished"
    in_all = counts.get("trials_in_all")
    spent = book.asked >= counts["questions"] or bool(in_all) and sum(len(item.get("trials") or ()) for item in book.questions if item.get("retest_of") is None) >= in_all
    if spent and not book.retestable(counts["retests"]) and not book.pending():
        return "counts_used"
    if tc.no_progress(ROLE, STAGE):
        return "no_progress"
    return None


def _attribution(tc: Any, given: Any) -> dict[str, Any]:
    """What :func:`friday_one.questions.attribution` says of the stage's own records when it closes: kept with them, for the
    operator and the report; it never stops a task and no role is told."""
    try:
        told = questions.attribution(tc.log.read(), tc.task)
        problems = list(told["problems"])
        if told["chain"]["adopted"] is not None and told["chain"]["adopted"] != identity(current_bundle(tc, given)):
            problems.append("the program the stage closes with is not the one the records of its revisions adopt")
        return {"ok": not problems, "problems": problems}
    except Exception as error:  # noqa: BLE001 - a check of the records, not of the task
        return {"ok": None, "problems": [f"the records could not be read again: {type(error).__name__}: {error}"]}


def _retests_told(tc: Any, given: Any) -> dict[str, Any]:
    """What became of the task's counterexamples, with those tested again and met apart from those not tested again, and of each
    protected start that is a trial's scene whether its change was ever made in a run of the version in force
    (:func:`friday_one.retested.account`): kept with the stage's records whatever the options decide; no role is told."""
    try:
        told = retested.account(tc.log.read(), tc.task, protected=protected_starts(tc, given))
        return {"counts": told["counts"], "counterexamples": {run: {key: item[key] for key in ("question", "case", "asks_a_change", "shows", "repaired", "revision")}
                                                              for run, item in told["counterexamples"].items()}, "protected": told["protected"], "protected_counts": told["protected_counts"]}
    except Exception as error:  # noqa: BLE001 - an account of the records, not of the task
        return {"unreadable": f"{type(error).__name__}: {error}"}


def _digest(run: RunRecord) -> dict[str, Any]:
    from friday_one import report

    try:
        return report.practice_report(Path(run.public), name=run.name)
    except Exception:  # noqa: BLE001 - a run whose record cannot be read is named in the dossier without its digest
        return {"run": run.name}


def run(tc: Any, bundle: Any, *, scene_world: Any = None, operations: Any = None, challenge_turn: Callable[..., Any] | None = None) -> dict[str, Any]:
    """The challenge stage of ``tc``'s task on the frozen ``bundle``; ``{"bundle", "questions", "revisions"}``.

    ``scene_world``: the CPU scene world or a function that makes it (default: the Host's, made when first needed);
    ``operations``: the scene operations or a function of none (default: read from the scene world); ``challenge_turn``:
    ``(tc, k, run, verdict) -> {outcome, bundle, handed, code_changed, scope_changed, changed, ended_by}`` (default
    ``stage_develop.run_challenge_turn``; each ``k`` is used once, made or not). ``TaskStop`` passes; the Proposer's
    ``TurnsUsed`` ends its part.
    """
    P = prefix(tc)
    closed = _done(tc, f"{P}closed")
    if closed is None:
        recover(tc)
        actor_turn = challenge_turn or _challenge_turn()
        ctx = tc.context(ROLE, STAGE)
        ctx.extra["proposer"] = bench_of(tc, bundle, scene_world=scene_world, operations=operations)
        tools = toolset(tc, ctx)
        system_prompt = proposer.system_text(quotas(tc.campaign), tc.campaign)

        def between() -> None:
            if tc.stop_requested():
                raise TaskStop("a stop was asked for", hold=True)
            _settle_trials(tc, ctx)
            _handle_signs(tc, bundle, actor_turn)

        def finished() -> bool:
            between()
            return ended(tc) is not None

        between()  # what a restart left, before any turn
        try:
            while tc.turn_unfinished(ROLE, STAGE) or not finished():
                _copy_program(tc, ctx, current_bundle(tc, bundle))
                _permit(tc, ctx)
                n = tc._next_turn(ROLE, STAGE)  # the number TaskContext.turn gives the turn
                message = _message(tc, ctx, n)["message"]
                if tc.turn_unfinished(ROLE, STAGE):
                    message = _restarted(tc, ctx, n) + message
                runs = {run.name: _digest(run) for run in [*proposer._state(ctx).trial_runs(), *held_runs(tc)] if run.public is not None}
                tc.turn(ROLE, STAGE, message, tools, system_prompt=system_prompt, case=dossier(tc, STAGE), runs=runs)
        except TurnsUsed:
            pass  # the Proposer's part ends; its trials in flight are read and handled below
        between()
        revisions = len(_made_revisions(tc))
        closed = tc.log.once(f"{P}closed", lambda: {"bundle": current_bundle(tc, bundle), "questions": _summary(tc), "revisions": revisions,
                                                    "ended": ended(tc) or "turns_used", "attribution": _attribution(tc, bundle), "retested": _retests_told(tc, bundle),
                                                    "considered": questions.considered(tc.log.read(), tc.task)})
    return {key: closed[key] for key in ("bundle", "questions", "revisions")}


__all__ = ["ACTOR_STAGE", "AGAIN", "FIRST", "RESTARTED", "STAGE", "bench_of", "current_bundle", "dossier", "ended", "held_runs", "identity", "idle_turns", "judged",
           "make_start", "program_files", "recover", "run", "runs_of_version", "toolset", "trial_starts"]
