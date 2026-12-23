"""The ``curate`` stage of one task: the Curator's round, run after every task (design §8 and §9; C2 §9-§10).

``run(tc, final_bundle_or_None)`` does, in order:

1. **Host only.** The task's final frozen program is read and recorded (``<store>/curation/finals.json``); every run of
   the task (all program versions, trials and retests: the task's ``run:`` steps, or the episodes' own index when the
   episodes keep no steps) is ingested with the task's events, inside :func:`friday_one.curation.lift.identity`, which
   also parses the units of the final program and raises the task's events and conflicts; the gaps are looked for; the
   regressions that are owed are run; every state is derived.
2. **The session.** After an unresolved task (no final bundle) nothing is discovered, and the Curator is called only
   when a conflict is open. Otherwise the Curator's conversation of this task is opened with the fixed first message and
   taken turn by turn (:meth:`friday_one.task.TaskContext.turn`) until ``close_round`` or the end of the role's turns
   (:class:`friday_one.task.TurnsUsed`), or until ``session.turns_without_progress`` turns in a row changed nothing.
   :class:`friday_one.task.TaskStop` passes upward.
3. **Host only, with the episodes left.** The reliance runs rule V is waiting on
   (:meth:`friday_one.curation.gate.Gate.after_session`). Which are owed and where each starts is a function of the
   set of the store's rows, never of their order (:mod:`friday_one.curation.reliance`; the Host keeps the record of
   every start it ingests in ``<store>/curation/starts.json`` so that a registered case can be started from again),
   and every control that is owed is told on the step with what became of it (``reliance_owed``: run, not started
   for want of an episode, no start that can be rebuilt, no draft). Sweeps are off in rc1: they run only when the
   campaign's ``quotas.curator.sweeps`` (0 in rc1) allows them.
4. Every state is derived and, when what is offered changed, library version ``L<n>`` is released
   (:func:`friday_one.curation.view.release`) and registered as the package ``<tag>-l<n>`` an Actor is handed. The
   result: ``{"release": n | None, "funnel": {...}, "tokens": {turns, budget_tokens, full_tokens}, ...}`` (the round's
   tokens, its total, also on its line of ``rounds.json``).

**Starts.** The gate's starts are drawn by the Host from the campaign's gate pool (``seeds.pool``), never the
registered or the ordinary start; where nothing is on record the frozen original is run first (the gate does that). A
held-back start is never named to the session: the gate gives counts, the tools mask it, and :func:`run_reader` gives
the public digest of a run without any start, seed or scene, and without its printed output or result when the run is
from a held-back start.

**Episodes.** Every run of the round (the gate's, an adoption's, a regression's, a reliance run, and the originals run
for eligibility) is a run of the Curator: ``tc.episodes.bind("curator", "curate")`` when the episodes bind, asked for
the record of ``quotas.curator.record`` (``lean``) when its ``formal`` takes a ``record`` (a run recorded otherwise is
counted in ``not_lean``). ``B_e`` is the campaign's (``quotas.curator.episodes_per_round``, carried over up to
``episodes_carry_max``). A Curator call that ran episodes notes their wait at the GPU gate (``call.note(gpu_wait_s=...)``),
which a turn's wall clock leaves out. A control (the original, a program with an entry disabled, a reliance run) whose
bundle (program, entries and library code, by the digest of the linked directory) already has a valid run on file from
the same start is not run again: the run on file is given back, its step says ``reused``, and the episode the gate took
for it is returned to the round (``ledger/controls.json`` of the store).

**Bundles.** What the gate links (a copy, a program with an entry disabled) is frozen before it runs, as an Actor's
submission is: its package registered (``development.register_package``), a development session written with today's
``handover.json``, and frozen with the plan of the task's formal runs (``freeze(session_dir, label, task=) -> frozen
record``: the keyword, ``tc.freeze``, or :func:`friday_one.curation.ports.default_freezer` of the campaign). Labels are
made of the task and the content, so a bundle written again is the same bundle. Without a freezer the round runs no
episode. A run the episodes give again for a run asked again (a repeat of a start) is refused, not read twice.

**Resumable.** Every effect is a step of the task's log. A Host step that writes the store (phase 1, the regressions,
each Curator tool call that writes, phase 3, the release) copies the store before it starts and puts it back when the
step is found interrupted or failed, then does it again; an episode inside one is a step of its own
(``<step>:ep:<k>``), so doing the step again replays every run that finished from the log, and a run a kill left with a
complete record is adopted (its ``run_named`` line). A Curator call a kill interrupted is completed by the Host before
the conversation goes on, and its result is told in the next message. Calling ``run`` again after a kill therefore
repeats no episode that has a complete summary.
"""

from __future__ import annotations

import contextlib
import functools
import hashlib
import json
import os
import re
import shutil
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one import forms, inquiry, library_use, methods, task_order, transfer
from friday_one import identity as campaign_identity
from friday_one import outcome as kept_programs  # track U
from friday_one.curation import allocation, candidates, conflicts, gate_end, index, ledger, likeness, planning_view, ports, reliance, replay, states
from friday_one.curation import adapter as adapter_module
from friday_one.curation import store as store_module
from friday_one.curation import told as told_texts
from friday_one.curation.gate import Allowance, Gate, GateParams, OutOfEpisodes, RecordReader, regression_runs_again, start_key, undecided
from friday_one.curation.lift import CodeStore, FrozenProgram, Workshop, identity
from friday_one.curation.long_calls import LongCalls, unanswered
from friday_one.curation.tools import Curation, _regression_pairs
from friday_one.curation.tools import register as register_curation_tools
from friday_one.curation.view import offered_entries, register_library_tools

STAGE = "curate"
ROLE = "curator"
PREFIX = "curate:"
FOLLOWED_WHY = "the task's program was revised after the round's runs: a later round makes it, when there is one"  # `Round.follow`
CONTROLS = ("original", "disabled", "reliance")  # the gate's runs of a program without the entry under test: used again from the store when on file
SYSTEM_FILE = Path(__file__).resolve().with_name("docs") / "curator_system.md"
PROGRAM_FILES = ports.PROGRAM_FILES
HIDDEN_KEYS = frozenset({"seed", "seeds", "start", "starts", "scene", "case", "case_label"})

FIRST = (
    "The round after task {index} of {count} begins. Its final frozen program is in the store: `units` lists its units "
    "and every skill of it is owed a disposition. `worklist` shows what is owed, what is ready and the budget left. "
    "When you are done, `close_round` closes the round."
)
FIRST_UNRESOLVED = (
    "Task {index} of {count} ended without a frozen program that met its outcome: nothing of it is examined in this "
    "round. A conflict is open, and it is owed a disposition: `worklist` lists it. When you are done, `close_round` "
    "closes the round (`none` says in one sentence what you looked at)."
)
# The same turn where the campaign offers what the Host holds of such a task (``curator.unresolved_tasks`` is ``read``).
FIRST_UNRESOLVED_READ = (
    "Task {index} of {count} ended without an accepted program: nothing of it is owed a disposition in this round, and "
    "what the host holds of it can be read (`units`, `runs`). A conflict is open, and it is owed a disposition: "
    "`worklist` lists it. When you are done, `close_round` closes the round (`none` says in one sentence what you "
    "looked at)."
)
AGAIN = "Go on with the round. `worklist` tells what is still owed and the budget left; `close_round` closes the round."
COMPLETED = "The Host restarted during your call `{tool}` (call {n}). It completed the call; its result follows.\n\n{text}\n\n"
WAIT_SLICE_S = 1.0  # how often a stop is read while a call of the Curator runs on after its turn


# ================================================================================================ small things
_tree_digest = allocation.tree_digest


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(json.dumps(value, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def _read_json(path: Path, default: Any) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def _field(thing: Any, name: str, default: Any = None) -> Any:
    return thing.get(name, default) if isinstance(thing, Mapping) else getattr(thing, name, default)


def _accepts(function: Any, name: str) -> bool:
    import inspect

    try:
        parameters = inspect.signature(function).parameters
    except (TypeError, ValueError):
        return False
    return name in parameters or any(item.kind is inspect.Parameter.VAR_KEYWORD for item in parameters.values())


def _plain(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


def _scrub(value: Any) -> Any:
    """A digest without any start, seed, scene or case: what names a start is never in what a session reads of a run."""
    if isinstance(value, Mapping):
        return {key: _scrub(item) for key, item in value.items() if str(key) not in HIDDEN_KEYS}
    if isinstance(value, (list, tuple)):
        return [_scrub(item) for item in value]
    return value


def make_start(task: str, seed: int, scene: Any = None) -> Any:
    from friday_one.episodes import Start

    return Start(task, int(seed), scene)


def start_of(key: str, pool: Sequence[Any] = ()) -> Any | None:
    """The start named ``key`` (``<task>/seed<n>``), from ``pool`` when it is there. A registered case is only found in the pool."""
    found = next((start for start in pool if start_key(start) == key), None)
    if found is not None:
        return found
    matched = re.fullmatch(r"(.+)/seed(\d+)", str(key))
    return make_start(matched.group(1), int(matched.group(2))) if matched else None


def start_from(key: Any, pool: Sequence[Any] = ()) -> Any | None:
    """A start as a log keeps it: the machine's ``{task, seed, scene}`` or the store's ``<task>/seed<n>``."""
    if isinstance(key, Mapping):
        if key.get("task") is None or key.get("seed") is None:
            return None
        scene = key.get("scene")
        return make_start(str(key["task"]), int(key["seed"]), tuple(scene) if isinstance(scene, list) else scene)
    return start_of(str(key or ""), pool)


def gate_pool(campaign: Any, task: str) -> list[Any]:
    """The task's gate pool: the campaign's ``seeds.pool``, never the registered start nor the ordinary one."""
    seeds = campaign.seeds
    barred = {int(seeds["first"]), int(seeds["ordinary"])}
    return [make_start(task, int(seed)) for seed in seeds["pool"] if int(seed) not in barred]


def system_prompt(campaign: Any = None) -> str:
    """The Curator's system text for ``campaign``: the file, byte for byte, when the campaign sets no option that changes a
    sentence of it (and for None); else the file with the sentences of those options (:mod:`friday_one.curation.told`)."""
    from friday_one.curation import carried, told

    base = SYSTEM_FILE.read_text(encoding="utf-8")
    if campaign is None:
        return base
    return told.system_text(base, methods.effective(campaign), carried=bool(carried.initial(campaign)))


# ================================================================================================ the final program
def program_of(bundle: Mapping[str, Any], *, task: str, into: Path) -> FrozenProgram:
    """The frozen program of a bundle (``session_dir``, ``label``, ``bundle_hash``) as a directory the gate links and runs
    from: the session's ``actor_out`` files and the registered package its hand-over names (``package/``)."""
    session = Path(bundle["session_dir"])
    out = session / "actor_out"
    if into.exists():
        shutil.rmtree(into)
    into.mkdir(parents=True)
    for name in PROGRAM_FILES:
        if (out / name).is_file():
            shutil.copyfile(out / name, into / name)
    handover = _read_json(session / "handover.json", {})
    named = handover.get("package") or {}
    if named.get("label"):
        source = session.parent / "packages" / str(named["label"])
        shutil.copytree(source, into / "package", ignore=shutil.ignore_patterns("registration.json"))
    return FrozenProgram.read(into, task=task, bundle=str(bundle["bundle_hash"]))


SUBMITTED_FILE = "submitted.json"
KEPT_NOTES = ("refused", "error")  # the kinds of note on the round's record that say how a call ended: not undone with what the call wrote
PART, GONE = ".part", ".gone"  # after a copy's name (`Round._copy_store`): one being written, one being removed; neither is ever put back


def submitted_of(runs: Sequence[tuple[Any, Any, str]], program: str | None = None) -> dict[str, Any] | None:
    """The last submitted program of a task that ended without an accepted one, as a bundle record (``session_dir``,
    ``label``, ``bundle_hash``, and the ``run`` it is read from): the program of the task's last valid formal run, which
    is the program whose units the ledger keeps for such a task (:func:`friday_one.curation.ledger.ingest_task`). None
    when the task has no valid formal run or the session of that run cannot be found. It is kept for reading only:
    nothing links it, runs it or lifts from it. ``program`` (track U): the bundle hash of the program the Host kept of
    the task (:mod:`friday_one.outcome`); then the last valid formal run of that program is the one read."""
    for run, verdict, role in reversed(list(runs)):
        if role != "own_frozen" or not getattr(run, "valid", False) or verdict is None or not getattr(verdict, "valid", False):
            continue
        summary = getattr(run, "summary", None) or {}
        if program is not None and (summary.get("bundle_hash") or (summary.get("plan") or {}).get("program_sha256")) != program:
            continue
        session = ledger.session_dir_of(run.host_dir, summary)
        if session is None or not (session / "actor_out").is_dir():
            return None
        return {"session_dir": str(session), "label": session.name, "bundle_hash": summary.get("bundle_hash") or (summary.get("plan") or {}).get("program_sha256"), "run": str(run.name)}
    return None


def kept_and_submitted(runs: Sequence[tuple[Any, Any, str]], kept: str | None) -> tuple[str | None, dict[str, Any] | None]:
    """One decision for the two records of a task without an accepted program (``submitted.json`` and the ledger's
    units): the program the Host kept, when a valid formal run of it can be read; else no kept program, and the last
    submitted one as in 1.0. So the two never name two programs."""
    last = submitted_of(runs, kept)
    if last is None and kept is not None:
        kept, last = None, submitted_of(runs)
    return kept, last


def _handover_tools(bundle: Mapping[str, Any] | None) -> list[str] | None:
    if not bundle:
        return None
    told = _read_json(Path(bundle["session_dir"]) / "handover.json", {}).get("tool_names")
    return list(told) if told else None


# ================================================================================================ bundles
class Bundler:
    """Freezes a directory the gate linked (``program.py``, optionally ``skill_model.json``, a monitor's two files and
    ``package/``) into a bundle ``episodes.formal`` runs: ``{session_dir, label, bundle_hash}``.

    The package is registered under ``cur-<digest>`` and the session written under ``cur<digest>`` (both of its
    content), with today's ``handover.json``; ``freeze(session_dir, label)`` freezes it (a label frozen before gives its
    record). ``known``: directories that are frozen bundles already (the tasks' final programs).
    """

    def __init__(self, where: Any, freeze: Callable[[Path, str], Mapping[str, Any]], *, tool_names: Callable[[str], Sequence[str]],
                 instruction: Callable[[str], str] = lambda task: task, kit_dir: Path | None = None) -> None:
        self.where, self.freeze, self.tool_names, self.instruction = where, freeze, tool_names, instruction
        self.kit = {} if kit_dir is None else {"kit_dir": kit_dir}  # the kit the campaign's programs have (``submissions.kit_dir_of``), named in a hand-over
        self.known: dict[Path, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def know(self, directory: Path, bundle: Mapping[str, Any]) -> None:
        self.known[Path(directory).resolve()] = {key: bundle[key] for key in ("session_dir", "label", "bundle_hash") if key in bundle}

    def _package(self, source: Path, task: str) -> dict[str, Any]:
        from friday_agent import development

        label = f"cur-{_tree_digest(source)[:24]}"
        target = self.where.host_only / "dev" / "packages" / label
        if not (target / "registration.json").is_file():
            development.register_package(self.where, label, source, by="host", note="a library the Curator's gate runs a program with (friday_one.stage_curate)",
                                         tool_names=list(self.tool_names(task)))
        return ports.registered(self.where, label)

    def __call__(self, directory: Path | str, task: str) -> dict[str, Any]:
        from friday_one import submissions

        directory = Path(directory).resolve()
        if directory in self.known:
            return dict(self.known[directory])
        with self._lock:
            label = f"cur{hashlib.sha256(f'{task}|{_tree_digest(directory)}'.encode('utf-8')).hexdigest()[:24]}"
            session = self.where.host_only / "dev" / label
            if not session.is_dir():
                package = self._package(directory / "package", task) if (directory / "package" / "package.json").is_file() else None
                monitor = (directory / "monitor.py").is_file() and (directory / "monitor_spec.json").is_file()
                handover = submissions.handover_record(label, task=self.instruction(task), tool_names=list(self.tool_names(task)), package=package,
                                                       account_required=False, exported={}, extra={"made_by": "curation", "of": task}, **self.kit)
                handover.update(skill_model=(directory / "skill_model.json").is_file(), monitor_required=monitor)
                files = {name: (directory / name).read_bytes() for name in PROGRAM_FILES if (directory / name).is_file()}
                session = ports.write_session(self.where, label, files, handover)
            frozen = ports.call_freeze(self.freeze, session, label, task)
        return {"session_dir": str(session), "label": label, "bundle_hash": frozen.get("bundle_hash")}


# ================================================================================================ episodes, as steps
class StoredAllowance(Allowance):
    """The round's episodes, counted in a file of the store (so that putting the store back puts the count back)."""

    def __init__(self, limit: int, path: Path, *, extra: int = 0) -> None:
        self._path, self.extra = Path(path), int(extra)
        self.reload()
        super().__init__(limit, self._spent)

    @property  # type: ignore[override]
    def spent(self) -> int:
        return self._spent

    @spent.setter
    def spent(self, value: int) -> None:
        self._spent = int(value)
        self._write()

    @property  # type: ignore[override]
    def skills(self) -> int:
        """What the round spent on gates of a waiting skill (``curator.skill_episodes`` ``reserve``)."""
        return self._skills

    @skills.setter
    def skills(self, value: int) -> None:
        self._skills = int(value)
        self._write()

    def _write(self) -> None:
        _write_json(self._path, {"limit": self.limit, "spent": self._spent, **({"extra": self.extra} if self.extra else {}), **({"for_waiting_skills": self._skills} if self._skills else {})})

    def reload(self) -> None:
        """The count as the file holds it now (after the store was put back)."""
        told = _read_json(self._path, {})
        self._spent, self._skills = int(told.get("spent", 0)), int(told.get("for_waiting_skills", 0))


class LoggedEpisodes:
    """``formal`` for the gate: every run a step ``<scope>:ep:<k>`` of the task's log, inside the Host step ``scope``.

    A step done replays its run from the log (no episode); a step a kill left with a run whose record is complete adopts
    that run (its ``run_named`` line after the step started); any other runs (through ``inner``, the machine's episodes).
    """

    def __init__(self, log: Any, inner: Any, bundler: Bundler | None, *, read_verdict: Callable[[Any], Any] | None = None, record: str | None = "lean",
                 open_controls: Sequence[str] = ("reliance",)) -> None:
        self.log, self.inner, self.bundler = log, inner, bundler
        self.open_controls = tuple(open_controls)  # the controls whose undetermined run shows nothing (``curator.disabled_undetermined`` adds ``disabled``)
        self.read_verdict = read_verdict
        self.record = record
        # The machine's episodes take ``record`` always and say in the run's step whether theirs recorded it as asked
        # (``takes_record``); ``again``: each run asked by a step of its own is a run of its own (the gate's repeat).
        self._passes_record = record is not None and _accepts(getattr(inner, "formal", None), "record")
        told = getattr(inner, "takes_record", None)
        self.takes_record = self._passes_record and (told if isinstance(told, bool) else True)
        self.asks_again = _accepts(getattr(inner, "formal", None), "again")
        self.not_lean = 0
        self.gpu_wait_s = 0.0
        self.run_root = Path(getattr(inner, "run_root", None) or getattr(getattr(inner, "inner", None), "run_root", None) or ".")
        self.scope: str | None = None
        self.count = 0
        self.made: list[str] = []
        # Controls on file (an original, a program with an entry disabled): the store that keeps them and the round's
        # allowance a control used again is given back to; ``_asked``: what the gate asks the next run for (``asked``).
        self.controls: Any = None
        self.controls_under: str | None = None  # the evaluator and environment a control is kept with (``allocation.under_digest``)
        self.allowance: Any = None
        self._asked: str | None = None
        self.reused: list[str] = []

    def asked(self, directory: Any, what: str) -> Any:
        """The gate's ``bundle_of``: notes what the next run is for (``original``, ``copy``, ``disabled``, ...)."""
        self._asked = what
        return directory

    @contextlib.contextmanager
    def within(self, scope: str) -> Iterator[None]:
        previous, count = self.scope, self.count
        self.scope, self.count = scope, 0
        try:
            yield
        finally:
            self.scope, self.count = previous, count

    # ---------------------------------------------------------------------------------- runs and verdicts again
    def run_of(self, name: str, purpose: str, start: Any) -> Any:
        if hasattr(self.inner, "run_of"):
            return self.inner.run_of(name, purpose, start)
        from friday_one.episodes import Run

        host = self.run_root / "host_only" / name
        summary = _read_json(host / "summary.json", None)
        valid = isinstance(summary, Mapping) and summary.get("valid") is True and not summary.get("invalid_reasons") and "refused" not in summary
        return Run(name=name, directory=self.run_root / "public" / name, host_dir=host, purpose=purpose, start=start, valid=valid, summary=summary)

    @staticmethod
    def _verdict(told: Mapping[str, Any]) -> Any:
        from friday_one.episodes import Verdict

        return Verdict(valid=bool(told.get("valid")), completed=told.get("completed"), principles=dict(told.get("principles") or {}))

    def _outputs(self, run: Any, verdict: Any, bundle: Mapping[str, Any]) -> dict[str, Any]:
        return {"run": str(run.name), "valid": bool(getattr(run, "valid", False)),
                "verdict": {"valid": bool(_field(verdict, "valid", False)), "completed": _field(verdict, "completed"), "principles": dict(_field(verdict, "principles", None) or {})},
                "bundle": {key: bundle.get(key) for key in ("label", "bundle_hash")}}

    def _names_done(self) -> set[str]:
        """The runs earlier steps of the curation were given."""
        return {str(told["run"]) for sid, told in self.log.state().done_with(PREFIX) if ":ep:" in sid and isinstance(told.get("run"), str)}

    def _named(self, sid: str) -> str | None:
        """The run named (``run_named``) after the last start of ``sid``: the run a kill interrupted in it, if any."""
        events = self.log.read()
        started = max((event.get("seq", 0) for event in events if event.get("kind") == "step_started" and event.get("step") == sid), default=0)
        names = [event.get("run") for event in events if event.get("kind") == "run_named" and event.get("seq", 0) > started and event.get("run")]
        return str(names[-1]) if names else None

    def _adopt(self, name: str, purpose: str, start: Any, bundle: Mapping[str, Any]) -> dict[str, Any] | None:
        """The outputs of the run ``name`` a kill interrupted, when its record is complete; else None."""
        reader = self.read_verdict or getattr(self.inner, "_verdict", None)
        if reader is None:
            return None
        run = self.run_of(name, purpose, start)
        if run.summary is None:
            return None
        if not run.valid:
            return self._outputs(run, self._verdict({"valid": False}), bundle)
        scorer = getattr(self.inner, "scorer", None)
        try:
            if scorer is not None:
                scorer.score(run)
            verdict = reader(run)
        except Exception:  # noqa: BLE001 - not scored: the run is not adopted and runs again
            return None
        return self._outputs(run, verdict, bundle)

    def formal(self, bundle: Any, start: Any, purpose: str) -> tuple[Any, Any]:
        if self.scope is None:
            raise RuntimeError("an episode of the curation runs inside a step of the Host")
        from friday_one.episodes import ScoringIncomplete

        self.count += 1
        sid = f"{self.scope}:ep:{self.count}"
        what, self._asked = self._asked, None
        directory = Path(bundle) if isinstance(bundle, (str, Path)) else None
        inputs = {"start": start_key(start), "purpose": purpose, "bundle": _tree_digest(directory) if directory is not None else _field(bundle, "bundle_hash")}
        control = what in CONTROLS and directory is not None and self.controls is not None  # not an input of the step: a round begun before keeps its steps
        known = self.log.state().steps.get(sid)
        if known is not None and known.state == "open":
            self.log.interrupt(sid, how="redo")
            known = self.log.state().steps.get(sid)
        # Episodes that take ``again`` resume the step's run themselves (the run made for this step, adopted or planned
        # again by the machine); others: the run named after the step started, adopted here when its record is complete.
        named = self._named(sid) if known is not None and known.state == "interrupted" and not self.asks_again else None
        with self.log.step(sid, kind="cpu", **inputs) as step:
            if step.done_already:
                told = step.outputs
                if told.get("scoring_incomplete"):
                    raise ScoringIncomplete(str(told["scoring_incomplete"]))
                if told.get("refused"):
                    from friday_one.episodes import EpisodeRefused

                    raise EpisodeRefused(("the_run_on_record_was_given_for_a_run_asked_again",), (str(told["refused"]),))
                if control and told.get("reused"):
                    self._give_back()
                elif control and told.get("valid"):
                    self._keep(inputs, told, what)
                return self.run_of(told["run"], purpose, start), self._verdict(told["verdict"])
            if control:  # a valid control on file for this bundle (program, entries, library code) and start is used again, never run again
                on_file = self.controls.control_on_file(self._control_key(inputs), inputs["start"])
                if on_file is not None and not self._decides_nothing(what, on_file["verdict"]):
                    step.done(run=on_file["run"], valid=True, verdict=on_file["verdict"], bundle=on_file.get("frozen") or {}, reused=on_file["run"], control=what)
                    self._give_back()
                    self.reused.append(str(on_file["run"]))
                    return self.run_of(on_file["run"], purpose, start), self._verdict(on_file["verdict"])
            frozen = dict(bundle) if directory is None else (self.bundler(directory, start.task) if self.bundler is not None else {"session_dir": str(directory)})
            adopted = self._adopt(named, purpose, start, frozen) if named else None
            if adopted is not None:
                step.done(**adopted, adopted=True)
                if control and adopted["valid"]:
                    self._keep(inputs, adopted, what)
                return self.run_of(adopted["run"], purpose, start), self._verdict(adopted["verdict"])
            from friday_one.episodes import LEAN_FORMAL_PURPOSES

            record = self.record if purpose in LEAN_FORMAL_PURPOSES else None  # the episodes record lean only a check; any other run whole (``friday_one.inquiry``)
            options: dict[str, Any] = {"record": record} if self._passes_record else {}
            if self.asks_again:
                options["again"] = sid
            if not self.takes_record:
                self.not_lean += 1
            try:
                run, verdict = self.inner.formal(frozen, start, purpose, **options)
            except ScoringIncomplete as error:
                step.done(run=None, scoring_incomplete=str(error))
                raise
            except Exception as refused:
                self.gpu_wait_s += float(getattr(refused, "gpu_wait_s", None) or 0.0)
                raise
            self.gpu_wait_s += float(getattr(run, "gpu_wait_s", None) or 0.0)
            if str(run.name) in self._names_done():
                from friday_one.episodes import EpisodeRefused

                step.done(run=None, refused="the episodes gave a run on record for a run asked again", given=str(run.name))
                raise EpisodeRefused(("the_run_on_record_was_given_for_a_run_asked_again",),
                                     (f"{run.name} was given for {sid}, and it is the run of an earlier step: a repeat is a run of its own",))
            self.made.append(str(run.name))
            outputs = self._outputs(run, verdict, frozen)
            step.done(**outputs, record=record if self.takes_record else None)
            if control and outputs["valid"]:
                self._keep(inputs, outputs, what)
            return run, verdict

    def _control_key(self, inputs: Mapping[str, Any]) -> str:
        return inputs["bundle"] if self.controls_under is None else f"{inputs['bundle']}@{self.controls_under}"

    def _keep(self, inputs: Mapping[str, Any], told: Mapping[str, Any], what: str | None) -> None:
        """A valid control run, kept in the store by its bundle and start (the first one kept stays)."""
        if not (told.get("verdict") or {}).get("valid") or self._decides_nothing(what, told["verdict"]):
            return
        self.controls.keep_control(self._control_key(inputs), inputs["start"], {"run": told["run"], "verdict": dict(told["verdict"]), "what": what, "frozen": dict(told.get("bundle") or {})})

    def _decides_nothing(self, what: str | None, verdict: Mapping[str, Any]) -> bool:
        """Whether the reading of a run with an entry disabled is left open where that shows nothing (``open_controls``): its
        repeat is a run of its own, never this one from file."""
        return what in self.open_controls and undecided(self._verdict(verdict)) is not None

    def _give_back(self) -> None:
        """The episode the gate took for a control on file: no run was made."""
        if self.allowance is not None:
            self.allowance.spent = max(0, int(self.allowance.spent) - 1)


def _run_of_record(record: Mapping[str, Any], start: Any) -> Any:
    """A run as the machine's log keeps it (``machine.run_record``), its summary read again from the host's record."""
    from friday_one.episodes import Run

    host = Path(record["host_dir"]) if record.get("host_dir") else None
    summary = _read_json(host / "summary.json", None) if host is not None else None
    directory = Path(record["directory"]) if record.get("directory") else None
    return Run(name=str(record["name"]), directory=directory, host_dir=host, purpose=str(record.get("purpose") or ""), start=start, valid=bool(record.get("valid")), summary=summary)


# ================================================================================================ run_reader
def run_reader(store: Any, run_root: Path | str, *, digest: Callable[[Any], Mapping[str, Any]] | None = None,
               hidden: Callable[[], set[tuple[str, str]]] = set) -> Callable[[str, str], Any]:
    """What the Curator may read of a run (``steps``, ``calls``, ``evaluation``): the public digest of track E
    (:func:`friday_one.episodes.public_digest`), with no start, seed, scene or case anywhere in it, and without the
    program's printed output and result for a run from a held-back start (``hidden()``: ``(task, start key)``)."""
    from friday_one import report as reports
    from friday_one.episodes import Run, public_digest

    told_digest = digest or public_digest
    root = Path(run_root)

    def read(name: str, what: str) -> Any:
        info = store.ingested().get(name) or {}
        run = Run(name=name, directory=root / "public" / name, host_dir=root / "host_only" / name, purpose=str(info.get("purpose") or ""), start=None,
                  valid=bool(info.get("valid")), summary=None)
        report = dict(told_digest(run))
        held = (str(info.get("task")), str(info.get("start"))) in hidden()
        if what == "calls":
            told: dict[str, Any] = {"calls": report.get("calls"), "log": reports.call_log(run.directory)[:60]}
        elif what == "evaluation":
            told = {"ended": report.get("ended"), "monitor": report.get("monitor"), **({} if held else {"result": report.get("result"), "stdout_tail": report.get("stdout_tail")})}
        else:
            told = {"ended": report.get("ended"), "steps": report.get("steps"), "plan": report.get("plan"), "frames": report.get("frames")}
        return _scrub(told)

    return read


def _beside(store: Path) -> tuple[Path, Path]:
    """The names of what a store is put back from (:meth:`Round._restore`): the whole one that takes its place, and the one it replaces."""
    return store.with_name(f".{store.name}.restoring"), store.with_name(f".{store.name}.replaced")


def _put_in_place(store: Path) -> None:
    """Ends a putting back that a kill stopped between its two renames: the store was moved out of the way, which is done only
    once the one that takes its place is whole. A call that was refused is done before what it wrote is undone, so no step
    would put this store back, and the next start would open an empty one."""
    aside, replaced = _beside(store)
    if aside.is_dir() and replaced.is_dir() and not (store.is_dir() and any(store.iterdir())):
        os.rename(aside, store)
        shutil.rmtree(replaced, ignore_errors=True)


# ================================================================================================ the round
class Round:
    """One curation round: what the four phases share (see the module's text)."""

    def __init__(self, tc: Any, final_bundle: Mapping[str, Any] | None, *, freeze: Callable[[Path, str], Mapping[str, Any]] | None = None,
                 reader: Callable[..., Any] | None = None, read_verdict: Callable[[Any], Any] | None = None, params: GateParams | None = None,
                 salt: str | None = None) -> None:
        self.tc = tc
        self.campaign = tc.campaign
        self.final = dict(final_bundle) if final_bundle else None
        _put_in_place(Path(self.campaign.store_dir if tc.store is None else tc.store.dir))
        self.store = tc.store if tc.store is not None else store_module.Store(self.campaign.store_dir)
        self.base = Path(tc.dir) / "curate"
        self.library_root = Path(tc.library_root) if tc.library_root is not None else Path(self.campaign.run_root) / "host_only" / "library"
        self.code = CodeStore(Path(self.store.dir) / "code")
        self.notes_dir = Path(self.store.dir) / "curation"
        quotas = self.campaign.quotas.get("curator") or {}
        self.params = params or GateParams(n_w=int(quotas.get("working_starts", 3)), n_c=int(quotas.get("confirmation_starts", 3)), repairs=int(quotas.get("repairs_at_confirmation", 1)),
                                           regression_max=int(quotas.get("regression_pairs", 12)), n_ind=int(quotas.get("n_ind", 2)),
                                           sweeps=int(quotas.get("sweeps", 0) or 0),
                                           third_run=bool(methods.value(self.campaign, "curator.third_run")),
                                           confirmation_required=int(methods.value(self.campaign, "curator.confirmation_floor")) >= 1,
                                           rerun=str(methods.value(self.campaign, "curator.rerun")), disabled_run=str(methods.value(self.campaign, "curator.disabled_run")),
                                           skill_episodes=str(methods.value(self.campaign, "curator.skill_episodes")),
                                           disabled_undetermined=str(methods.value(self.campaign, "curator.disabled_undetermined")),
                                           disabled_value=str(methods.value(self.campaign, "curator.disabled_value")),
                                           call_check=str(methods.value(self.campaign, "curator.call_check")), gate_end=str(methods.value(self.campaign, "curator.gate_end")),
                                           credit=str(methods.value(self.campaign, "curator.credit")))
        self.state_params = states.Params(n_ind=self.params.n_ind, tasks_for_verified=int(quotas.get("tasks_for_verified", 2)), repairs=self.params.repairs)
        self.inner = tc.episodes.bind(ROLE, STAGE) if hasattr(tc.episodes, "bind") else tc.episodes
        # The freezer of the episodes the round runs on (their plan, their runner's campaign file and bundle hash), as the
        # Actor's submissions are frozen; the campaign's by its files when the episodes name none.
        self.freeze = freeze if freeze is not None else (getattr(tc, "freeze", None) or ports.episodes_freezer(tc.episodes) or ports.default_freezer(self.campaign))
        self.salt = salt if salt is not None else campaign_identity.draw_salt(self.campaign)
        self.reader = reader
        self.read_verdict = read_verdict
        self._programs: dict[str, FrozenProgram] = {}
        self._submitted: dict[str, FrozenProgram] = {}
        self._accepted: tuple[Any, frozenset[str]] = (None, frozenset())
        self.completed: list[dict[str, Any]] = []
        self.long: LongCalls | None = None  # the session's writing call without an answer yet; made with its tools
        from friday_one import submissions
        from friday_one.curation import units

        try:
            kit = submissions.kit_names(submissions.kit_dir_of(self.campaign))
        except ValueError:  # a kit whose files are not the ones digested: its names are not given, and a draft that calls one fails G1
            kit = ()
        self.workshop = Workshop(self.base / "scratch", tool_names=sorted(units.tool_names()), kit_names=kit)
        self.bundler: Bundler | None = None
        if self.freeze is not None:
            from friday_agent.rehearsal import Places

            where = Places(root=Path(self.campaign.run_root), config=Path(self.campaign.dir) / "config-not-used")
            self.bundler = Bundler(where, self.freeze, tool_names=self.tool_names_of, instruction=self._instruction, kit_dir=submissions.kit_dir_of(self.campaign))
        self.episodes = LoggedEpisodes(tc.log, self.inner, self.bundler, read_verdict=read_verdict, record="lean" if quotas.get("record", "lean") == "lean" else None,
                                      open_controls=("reliance", *(("disabled",) if self.params.disabled_undetermined == "no_outcome" else ())))

    # ---------------------------------------------------------------------------------- places and records
    def _instruction(self, task: str) -> str:
        try:
            return str(self.campaign.instruction(task))
        except (KeyError, AttributeError, TypeError):
            return task

    def finals(self) -> dict[str, dict[str, Any]]:
        return _read_json(self.notes_dir / "finals.json", {})

    def accepted_tasks(self) -> frozenset[str]:
        """The tasks with a final frozen program on record, read again only when the file changed (the tools ask often)."""
        path = self.notes_dir / "finals.json"
        try:
            stat = path.stat()
        except FileNotFoundError:
            return frozenset()
        stamp = (stat.st_mtime_ns, stat.st_size)
        if self._accepted[0] != stamp:
            self._accepted = (stamp, frozenset(self.finals()))
        return self._accepted[1]

    def tool_names_of(self, task: str) -> list[str]:
        from friday_one.curation import units

        return _handover_tools(self.finals().get(task)) or sorted(units.tool_names())

    def program(self, task: str) -> FrozenProgram:
        if task not in self._programs:
            bundle = self.finals().get(task)
            if bundle is None:
                raise KeyError(f"no final frozen program of {task} is on record")
            told = program_of(bundle, task=task, into=self.base / "programs" / store_module.slug(task))
            if self.bundler is not None:
                self.bundler.know(told.directory, bundle)
            self._programs[task] = told
        return self._programs[task]

    def submitted(self) -> dict[str, dict[str, Any]]:
        """Task -> the last submitted program of a task that ended without an accepted one (:func:`submitted_of`)."""
        return _read_json(self.notes_dir / SUBMITTED_FILE, {})

    def submitted_program(self, task: str) -> FrozenProgram:
        """That program as the tools read it (``KeyError``: the Host kept none, as for every such task of a 1.0 store).
        The bundler is not told of it: it is never linked and never run."""
        if task not in self._submitted:
            bundle = self.submitted().get(task)
            if bundle is None or not bundle.get("bundle_hash") or not Path(str(bundle.get("session_dir"))).is_dir():
                raise KeyError(f"no submitted program of {task} is on record")
            self._submitted[task] = program_of(bundle, task=task, into=self.base / "programs" / f"{store_module.slug(task)}--submitted")
        return self._submitted[task]

    def library(self) -> Path | None:
        """The package of the last release the store names, None for the empty library."""
        from friday_one.curation.view import LibraryView

        view = LibraryView.of(self.store, self.library_root)
        return view.package_dir if view.record.get("n") is not None else None

    # ---------------------------------------------------------------------------------- Host steps
    def _snapshot_dir(self, sid: str) -> Path:
        return self.base / "snapshots" / re.sub(r"[^A-Za-z0-9_.-]+", "_", sid)

    def _copy_store(self, sid: str) -> None:
        """The store as it stands before a step that writes it, whole or not at all: written under another name and given its own
        when it is complete (Friday 1.0.1). 1.0 wrote it in place, and a kill in the copy or in the removal of an earlier one
        left a part of the store that the next start took for the store."""
        snapshot = self._snapshot_dir(sid)
        part = snapshot.with_name(snapshot.name + PART)
        self._drop_copy(sid)
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copytree(self.store.dir, part)
        except Exception:  # the disk is full, say: nothing of the step was done, and what was copied is of no use
            shutil.rmtree(part, ignore_errors=True)
            raise
        os.rename(part, snapshot)

    def _drop_copy(self, sid: str) -> None:
        """The copy a step needs no more, removed under another name: what a kill leaves of it is never put back."""
        snapshot = self._snapshot_dir(sid)
        gone = snapshot.with_name(snapshot.name + GONE)
        shutil.rmtree(gone, ignore_errors=True)
        with contextlib.suppress(FileNotFoundError):
            os.rename(snapshot, gone)
        shutil.rmtree(gone, ignore_errors=True)

    def _set_part_aside(self, sid: str) -> None:
        """A copy a kill cut short is kept beside the others and told in the log. The store was not written yet: it stays as it is."""
        snapshot = self._snapshot_dir(sid)
        part = snapshot.with_name(snapshot.name + PART)
        if not part.is_dir():
            return
        number = 1
        while (kept := snapshot.with_name(f"{snapshot.name}.cut-{number}")).exists():
            number += 1
        os.rename(part, kept)
        self.tc.log.append("store_copy_cut", step=sid, kept=kept.name, files=sum(1 for path in kept.rglob("*") if path.is_file()), files_of_the_store=sum(1 for path in Path(self.store.dir).rglob("*") if path.is_file()))

    def _restore(self, sid: str, *, ended: bool = False) -> bool:
        """The store put back as it was before the step, from its whole copy. False: there is none, so the step had not begun to
        write, or the store was put back before. ``ended``: the step has ended, or ends here, and is not done again, so the notes of how it
        ended are kept (:meth:`_keep_notes`); where a kill cut it, the step done again writes its own."""
        self._set_part_aside(sid)
        snapshot = self._snapshot_dir(sid)
        if not snapshot.is_dir():
            return False
        target = Path(self.store.dir)
        aside, replaced = _beside(target)
        for left in (aside, replaced):
            if left.exists():
                shutil.rmtree(left)
        shutil.copytree(snapshot, aside)
        if ended:
            self._keep_notes(aside)
        if target.exists():
            os.rename(target, replaced)  # out of the way at once, not file by file
        os.rename(aside, target)
        shutil.rmtree(replaced, ignore_errors=True)
        if hasattr(self.store, "_entries_cache"):
            self.store._entries_cache = None
        allowance = getattr(self, "allowance", None)
        if isinstance(allowance, StoredAllowance):
            allowance.reload()  # the count is the store's: put back with it (a kill in a gate is not charged twice)
        return True

    def _keep_notes(self, into: Path) -> None:
        """The lines a call that was refused, or that the Host could not complete, added to the round's record to say so
        (:data:`KEPT_NOTES`), written in the store that is about to take this one's place: they come with it, or this one still
        holds them. A failure to keep them changes nothing else."""
        with contextlib.suppress(Exception):
            record = self.curation._record_path().relative_to(self.store.dir)
            here, there = (store_module._read_lines(place / record) for place in (Path(self.store.dir), into))
            if kept := [line for line in here[len(there):] if line.get("kind") in KEPT_NOTES]:
                store_module._append_lines(into / record, kept)

    @contextlib.contextmanager
    def host_step(self, sid: str, **inputs: Any) -> Iterator[Any]:
        """A step that writes the store: copied before it starts, put back when it is found unfinished or fails."""
        log = self.tc.log
        known = log.state().steps.get(sid)
        if known is not None and known.state == "open":
            log.interrupt(sid, how="redo", restored=self._restore(sid))
        elif known is not None and known.state in ("interrupted", "failed"):
            self._restore(sid)
        with log.step(sid, kind="cpu", **inputs) as step:
            if step.done_already:
                yield step
                return
            self._copy_store(sid)
            try:
                with self.episodes.within(sid):
                    yield step
            except Exception:
                self._restore(sid, ended=True)
                self._drop_copy(sid)
                raise
        self._drop_copy(sid)

    # ---------------------------------------------------------------------------------- the round's objects
    def setup(self) -> dict[str, Any]:
        def effect() -> dict[str, Any]:
            limit = self._limit()
            self.store.begin_round(self.tc.task)
            extra = {"skill_allowance": self._skill_allowance()} if self.params.skill_episodes == "allowance" else {}
            return {"round": self.tc.task, "limit": limit, **extra, "resolved": self.final is not None, "final": self.final}

        told = self.tc.log.once(f"{PREFIX}setup", effect, task=self.tc.task, final=self.final)
        self.store.round = told["round"]
        self.limit = int(told["limit"])
        self.allowance = StoredAllowance(self.limit, self.notes_dir / f"allowance-{store_module.slug(self.tc.task)}.json", extra=int(told.get("skill_allowance") or 0))
        reader = self.reader or RecordReader()
        self.gate: Gate | None = None
        if self.bundler is not None:
            self.episodes.controls, self.episodes.allowance = self.store, self.allowance
            under = campaign_identity.judged_under(self.campaign)
            self.episodes.controls_under = allocation.under_digest(under)
            self.gate = Gate(store=self.store, episodes=self.episodes, workshop=self.workshop, allowance=self.allowance, pool=lambda task: gate_pool(self.campaign, task),
                             scratch=self.base / "bundles", reader=reader, ingest=self._ingest, params=self.params, salt=self.salt, bundle_of=self.episodes.asked, under=under,
                             replaced=transfer.replaced(self))
        self.curation = Curation(store=self.store, code=self.code, workshop=self.workshop, gate=self.gate, programs=transfer.programs(self), recorded=transfer.recorded(self), library=None,
                                 task=self.tc.task if self.final is not None else None, run_reader=None, budgets=self._budgets, directory=self.notes_dir,
                                 unresolved=str(methods.value(self.campaign, "curator.unresolved_tasks")), submitted=self.submitted_program,
                                 finals=self.accepted_tasks, options=methods.effective(self.campaign))
        # The public digest the machine's episodes give (``HostEpisodes.public_digest``: track E's, read from the run's public record).
        self.curation.run_reader = run_reader(self.store, self.episodes.run_root, digest=getattr(self.inner, "public_digest", None), hidden=self.curation.hidden_starts)
        self.curation.inquiry = inquiry.desk(self)  # option ``inquiry.question``: None under ``off`` (1.0), and then no tool, step or sentence
        if methods.value(self.campaign, "curator.skill_form") == "ports":
            from friday_one.curation import schema, structure

            if not schema.kit_ready():  # a tree put together without the kit's part of the option: said here, before a session is opened
                raise RuntimeError(schema.KIT_NOT_READY)
            # A copy that takes a schema is checked against the forms its task's facts were observed in (the Host's table).
            self.workshop.observed = lambda task: (structure.read_table(self.store).get(task) or {}).get("facts")
        if methods.value(self.campaign, "curator.replay") == "told":
            self.curation.replay = functools.partial(replay.of_copy, self.curation, tools_of=self.tool_names_of,
                                                     rows_of=lambda name: forms.planner_rows(Path(self.episodes.run_root) / "public" / name))
        if methods.value(self.campaign, "curator.library_use") == "shown":
            self.curation.library_use = library_use.Shown(self.store, self.curation.hidden_runs)
        return told

    def _limit(self) -> int:
        told = getattr(self.inner, "curator_episodes", None)
        if callable(told):
            return int(told())
        carried = 0
        for line in _read_json(self.notes_dir / "rounds.json", []):
            carried = self.campaign.curator_episodes(carried) - int(line.get("spent", 0))
        return int(self.campaign.curator_episodes(carried))

    def _skill_allowance(self) -> int:
        """What is left for this round of its block's episodes beyond the rounds' own (``curator.skill_episodes`` ``allowance``)."""
        told = getattr(self.inner, "skill_episodes", None)
        if callable(told):
            return int(told())
        rounds = _read_json(self.notes_dir / "rounds.json", [])
        return allocation.block_left(len(rounds) + 1, [(n, line["limit"], line["spent"]) for n, line in enumerate(rounds, 1)])

    def _budgets(self) -> dict[str, Any]:
        budgets = self.campaign.budgets
        told: dict[str, Any] = {"turns": {"used": self.tc.turns_used(ROLE), "allowed": self.campaign.turns_allowed(ROLE)},
                                "tokens_per_turn": int(budgets["turn_tokens"][ROLE]), "wall_clock_s_per_turn": int(budgets["turn_wall_clock_s"][ROLE])}
        if hasattr(self.campaign, "stage_tokens") and "stage_tokens" in budgets:
            used = self.tc.stage_tokens_used(ROLE, STAGE) if hasattr(self.tc, "stage_tokens_used") else 0
            told["round_tokens"] = {"used": used, "allowed": int(self.campaign.stage_tokens(ROLE, STAGE))}
        if self.gate is not None:
            told.update(self.gate.allocation_told())
        return told

    @property
    def host_change(self) -> str:
        """What the step the Host's own change of a scene came in says in the library's ledger (``evidence.host_change``)."""
        return str(methods.value(self.campaign, "evidence.host_change"))

    def _ingest(self, run: Any, verdict: Any, *, bundle: Any, program_role: str, task: str, experiment: str | None, set: str, disabled: Sequence[str] = ()) -> None:
        program_role = transfer.ledger_role(self, run, task, program_role)  # a run of an adopted copy is a copy's (`transfer.adoption`); as given under the 1.0 rule
        relinked = None
        if set == "regression" and program_role == "own_frozen" and experiment is not None:
            relinked = self._relinked(bundle, task, self.store.experiment(experiment))
        with identity():
            ledger.ingest_run(self.store, adapter_module.run_input(run, verdict, program_role=program_role, experiment=experiment, set=set, disabled=list(disabled),
                                                                   **({"relinked": relinked} if relinked else {})),
                              scratch=self.base / "scratch", host_change=self.host_change)

    def _relinked(self, bundle: Any, task: str, experiment: Mapping[str, Any]) -> dict[str, Any] | None:
        """What a regression ran of a task's own program: the final program it linked again, the repaired entry, and what else
        in the library is not as the program was frozen with (:func:`friday_one.curation.reliance.other_entries`)."""
        program = self.program(task)
        if program.bundle is None:
            return None
        return {"of": str(program.bundle), "entry": experiment["entry"], "name": self.store.entry(experiment["entry"])["name"], "version": experiment["version"],
                "others": reliance.other_entries(Path(bundle), program, self.code.draft(experiment["version"]))}

    # ---------------------------------------------------------------------------------- phase 1
    def task_runs(self) -> list[tuple[Any, Any, str]]:
        """Every run of the task, in the order it ran, as ``(Run, Verdict, program_role)``: the machine's ``run:`` steps of the
        task's log (the Curator's own are the gate's to ingest), or the episodes' index when no such step is on record."""
        from friday_one.episodes import ScoringIncomplete

        found: list[tuple[Any, Any, str]] = []
        state = self.tc.log.state()
        steps = [(sid, told) for sid, told in state.done_with("run:") if not sid.startswith(f"run:{ROLE}:")]
        if steps:
            for _sid, told in steps:
                record = told.get("run") or {}
                if not isinstance(record, Mapping) or not record.get("name") or told.get("formal") is None:
                    continue  # a look: no program ran
                start = start_from(told.get("start"))
                if start is None:
                    continue
                run = _run_of_record(record, start)
                verdict = self.episodes._verdict(told["verdict"]) if told.get("verdict") else (self.episodes._verdict({"valid": False}) if told.get("formal") else None)
                found.append((run, verdict, "own_frozen" if told.get("formal") else "own_development"))
            return found
        index_of = getattr(self.inner, "index", None)
        if index_of is None:
            return found
        mine = {name for _sid, told in state.done_with(PREFIX) for name in [told.get("run")] if isinstance(name, str)}
        reader = self.read_verdict or getattr(self.inner, "_verdict", None)
        for line in index_of():
            if line.get("entry") != "episode" or line.get("task") != self.tc.task or line.get("class") not in ("formal", "practice") or not line.get("summary"):
                continue
            if line["run"] in mine:
                continue
            told_start = line.get("start") or {}
            run = self.episodes.run_of(str(line["run"]), str(line.get("purpose") or ""), make_start(told_start.get("task", self.tc.task), told_start.get("seed", 0), told_start.get("scene")))
            verdict = None
            if line["class"] == "formal" and reader is not None:
                try:
                    verdict = reader(run) if run.valid else self.episodes._verdict({"valid": False})
                except ScoringIncomplete:
                    verdict = None
            found.append((run, verdict, "own_frozen" if line["class"] == "formal" else "own_development"))
        return found

    def phase_host(self) -> dict[str, Any]:
        with self.host_step(f"{PREFIX}host:ingest", task=self.tc.task) as step:
            if not step.done_already:
                if self.final is not None:
                    finals = self.finals()
                    finals[self.tc.task] = {key: self.final.get(key) for key in ("session_dir", "label", "bundle_hash")}
                    _write_json(self.notes_dir / "finals.json", finals)
                runs = self.task_runs()
                # Track U: the program the Host kept of a task without an accepted one, when its rule ran (else None, and all is as it was).
                kept = None if self.final is not None else (kept_programs.kept_bundle(self.tc) or {}).get("bundle_hash")
                if self.final is None:
                    # A task that ended without an accepted program: where its last submitted program is, so that a later
                    # round can read it (``curator.unresolved_tasks``). Kept whatever the option says: it decides nothing.
                    kept, last = kept_and_submitted(runs, kept)
                    if last is not None:
                        _write_json(self.notes_dir / SUBMITTED_FILE, {**self.submitted(), self.tc.task: last})
                # The record of every start a run of this task was made from: what a later control needs to start from a
                # registered case again (a function of the set of starts: the file is the same whatever their order).
                reliance.remember(self.notes_dir / reliance.FILE, [run.start for run, _verdict, _role in runs if getattr(run, "start", None) is not None])
                with identity():
                    told = adapter_module.ingest_task(self.store, self.tc.task, runs, final_program=kept if self.final is None else self.final.get("bundle_hash"),
                                                      events=self.tc.log.read(), derive=False, scratch=self.base / "scratch", host_change=self.host_change)
                gaps = conflicts.detect_gaps(self.store)
                states.derive_all(self.store, params=self.state_params)
                step.done(runs=len(runs), units=told.get("units"), events=len(told.get("events") or ()), gaps=len(gaps))
        ingest = dict(step.outputs or {})
        if planning_view.on(self.curation):
            with self.host_step(f"{PREFIX}host:claims", task=self.tc.task) as step:
                if not step.done_already:
                    step.done(claims=self._claims())
        with self.host_step(f"{PREFIX}host:regressions", task=self.tc.task) as step:
            if not step.done_already:
                done = []
                for derived in states.derive_all(self.store, params=self.state_params):
                    if derived.kind != "entry" or derived.reason != "regression_owed" or self.gate is None:
                        continue
                    if not regression_runs_again(derived.detail.get("insufficient")):
                        continue  # the same pairs would read the same: the entry waits for its Curator, and no episode is spent
                    record = self.store.version(derived.item, derived.version) if derived.version else self.store.current_version(derived.item)
                    if not record or not record.get("inherits") or not self.code.has_draft(record["version"]):
                        continue
                    pairs = _regression_pairs(self.curation, derived.item, record["inherits"])
                    told = self.gate.regress(entry=derived.item, old_version=record["inherits"], new_version=record["version"], new_draft=self.code.draft(record["version"]), pairs=pairs)
                    done.append({"entry": derived.item, "outcome": told.get("outcome")})
                states.derive_all(self.store, params=self.state_params)
                step.done(regressions=done)
        regressions = (step.outputs or {}).get("regressions", [])
        with self.host_step(f"{PREFIX}host:candidates", task=self.tc.task) as step:
            if not step.done_already:  # what there is to look at, measured before the session opens; shown to no role, and nothing waits for it
                used = self._library_use()
                step.done(library_use=used, **candidates.write_round(
                    self.store, self.tc.task, programs=lambda task: likeness.program_of(self.curation, task), code=self.code, gate=self.gate, params=self.state_params,
                    bundles={task: told.get("bundle_hash") for task, told in self.finals().items()},
                    facts=lambda: {self.tc.task: candidates.forms_of_runs(run.directory for run, _verdict, role in self.task_runs() if role == "own_frozen")}))
        return {**ingest, "regressions": regressions}

    def follow(self, final: Mapping[str, Any]) -> dict[str, Any]:
        """Track Q (``inquiry.repair``; nobody calls it under the 1.0 rule): a revision of the task's program was taken after the round, and the
        store follows the task's official program. ``finals.json`` names it, so that every later copy of the task is made from it; the task's
        runs are entered as :meth:`phase_host` enters them (one already entered adds nothing; the revision's own are new), which puts the units
        of the revision; every state is derived again. One step that writes the store, made once and put back when found unfinished.

        What it does not do, and tells in its record for the round that will: a disposition is kept by its unit's ref and may now stand on a
        unit whose code the revision changed (``stand_on_other_code``; the disposition says in ``of`` which code it was made on), a unit the
        revision added has none (``added``), and one it dropped is gone with its disposition (``gone``). The copies of the task made before
        are of the program before (``copies_of_the_program_before``): none of them is run again (:mod:`friday_one.curation.cut_from`).
        The release of the round is not made again: what the revision's runs add to the records is read by the next round.
        The runs with an entry disabled that the task's program now owes are told as at the round's end (``reliance_owed``):
        the round has made none of this program, and a campaign's last round has no next one."""
        final = {key: final.get(key) for key in ("session_dir", "label", "bundle_hash")}
        with self.host_step(f"{PREFIX}host:follow", task=self.tc.task, final=final["bundle_hash"]) as step:
            if not step.done_already:
                finals = self.finals()
                was = (finals.get(self.tc.task) or {}).get("bundle_hash")
                before = {unit["ref"]: unit for unit in self.store.units(self.tc.task)}
                finals[self.tc.task] = final
                _write_json(self.notes_dir / "finals.json", finals)
                self._programs.pop(self.tc.task, None)
                runs = self.task_runs()
                reliance.remember(self.notes_dir / reliance.FILE, [run.start for run, _verdict, _role in runs if getattr(run, "start", None) is not None])
                with identity():
                    told = adapter_module.ingest_task(self.store, self.tc.task, runs, final_program=final["bundle_hash"], events=self.tc.log.read(), derive=False,
                                                      scratch=self.base / "scratch", host_change=self.host_change)
                gaps = conflicts.detect_gaps(self.store)
                states.derive_all(self.store, params=self.state_params)
                after = {unit["ref"]: unit for unit in self.store.units(self.tc.task)}
                changed = sorted(ref for ref in after if ref in before and after[ref].get("source_sha256") != before[ref].get("source_sha256"))
                made_before = sorted(str(item["id"]) for entry in self.store.entries() for item in entry.get("copies") or () if item.get("task") == self.tc.task)
                step.done(final=final["bundle_hash"], before=was, units_of=(self.store.units_record(self.tc.task) or {}).get("program"), runs=len(runs),
                          units=told.get("units"), events=len(told.get("events") or ()), gaps=len(gaps), changed=changed, added=sorted(set(after) - set(before)),
                          gone=sorted(set(before) - set(after)), stand_on_other_code=[ref for ref in changed if after[ref].get("disposition")],
                          copies_of_the_program_before=made_before, reliance_owed=self._reliance_told(self.reliance_account(), over=FOLLOWED_WHY),
                          **({"claims": self._claims()} if planning_view.on(self.curation) else {}))
        return dict(step.outputs or {})

    def _claims(self) -> dict[str, Any]:
        """Under ``curator.planning_view: claims``: the runs entered since the last round measured, and the claims of each task's program put as units.
        The program of a task is the one its copies are made from: an adopted copy where there is one (:func:`friday_one.transfer.adopted`)."""
        return planning_view.refresh(self.curation, run_root=self.episodes.run_root, tools_of=self.tool_names_of,
                                     sessions={**self.submitted(), **self.finals(), **transfer.adopted(self)})

    def _library_use(self) -> dict[str, Any]:
        """What the task's program did with the library it was written under (:mod:`friday_one.library_use`), for the record. The facts read are those of the
        runs a comparison on the task may read (``replay.runs_of``): none from a start a gate holds back."""
        bundle = self.finals().get(self.tc.task) if self.final is not None else self.submitted().get(self.tc.task)
        runs = [] if bundle is None else replay.runs_of(self.store, self.tc.task, str(bundle.get("bundle_hash")), hidden=self.curation.hidden_runs(), held_back=self.curation.hidden_starts())
        return library_use.at_the_end(self.store, ports.Bundles.of(self.campaign), self.tc.task, bundle, accepted=self.final is not None, calls=self.tc.role_dir("actor") / "tools.jsonl", runs=runs,
                                      rows=lambda name: forms.planner_rows(Path(self.episodes.run_root) / "public" / name), tools=self.tool_names_of(self.tc.task))

    # ---------------------------------------------------------------------------------- phase 2
    def calls_sid(self, n: int) -> str:
        return f"{PREFIX}call:{n}"

    def _next_call(self) -> int:
        prefix = f"{PREFIX}call:"
        numbers = [int(sid[len(prefix):]) for sid in self.tc.log.state().steps if sid.startswith(prefix) and sid[len(prefix):].isdigit()]
        return max(numbers, default=0) + 1

    def tools(self, ctx: Any) -> Any:
        """The Curator's tool set, each writing call one Host step of the task's log."""
        from friday_one.channel import Refusal, ToolSet
        from friday_one.curation.tools import TOOLS

        tools = ToolSet()
        writes = {name for name, _d, _s, _h, read_only in [*TOOLS, *inquiry.curator_tools(self.curation)] if not read_only}
        round_ = self

        class Logged:
            def register(self, name: str, description: str, schema: Any, handler: Callable[..., Any], **options: Any) -> None:
                if name not in writes:
                    Reading.register(name, description, schema, handler, **options)
                    return

                def work(sid: str, arguments: dict[str, Any], call: Any) -> str:
                    with round_.host_step(sid, tool=name, arguments=_plain(arguments)) as step:
                        try:
                            text = handler(arguments, call)
                        except Refusal as refusal:
                            round_.keep_result(sid, name, f"(refused) {getattr(refusal, 'sentence', refusal)}")
                            step.done(tool=name, refused=str(getattr(refusal, "sentence", refusal)))
                            raise
                        round_.keep_result(sid, name, str(text))
                        step.done(tool=name, chars=len(str(text)), sha256=hashlib.sha256(str(text).encode("utf-8")).hexdigest())
                    return text

                def logged(arguments: dict[str, Any], call: Any) -> str:
                    def begin() -> tuple[int, Callable[[], str]]:
                        n = round_._next_call()
                        round_.episodes.gpu_wait_s = 0.0
                        return n, lambda: work(round_.calls_sid(n), arguments, call)

                    return round_.long.answer(name, arguments, call, begin)

                round_.handlers[name] = handler
                tools.register(name, description, schema, logged, **options)

        class Reading:
            @staticmethod
            def register(name: str, description: str, schema: Any, handler: Callable[..., Any], **options: Any) -> None:
                tools.register(name, description, schema, round_.long.reading(handler), **options)

        self.handlers: dict[str, Callable[..., Any]] = {}
        self.writes = writes
        self.long = LongCalls(float(self.campaign.inline_wait_s), gpu_wait=lambda: self.episodes.gpu_wait_s)
        self.curation.parts = self.long.part
        register_curation_tools(Logged(), ctx)
        register_library_tools(Reading, ctx)
        task_order.offer(self, Reading)
        self._tools = tools
        return tools

    def toolset(self) -> Any:
        """The round's tools as its session has them; made now for a round that held no session."""
        if getattr(self, "_tools", None) is None:
            ctx = self.tc.context(ROLE, STAGE, curation=self.curation)
            self.curation.library = self.library()
            self.tools(ctx)
        return self._tools

    def complete_interrupted(self) -> None:
        """A Curator call a kill interrupted: put the store back and do the call again on the Host, with its arguments."""
        from friday_one.channel import CallContext, Refusal

        prefix = f"{PREFIX}call:"
        for sid, step in sorted(self.tc.log.state().steps.items(), key=lambda item: int(item[0][len(prefix):]) if item[0][len(prefix):].isdigit() else 0):
            if not sid.startswith(prefix) or not sid[len(prefix):].isdigit() or step.state not in ("open", "interrupted"):
                continue
            name, arguments = step.inputs.get("tool"), dict(step.inputs.get("arguments") or {})
            handler = self.handlers.get(str(name))
            if handler is None:
                continue
            call = CallContext(seq=0, tool=str(name), request=0, started=time.time(), cancelled=threading.Event())
            with self.host_step(sid, tool=name, arguments=arguments) as again:
                if again.done_already:
                    continue
                try:
                    text = handler(arguments, call)
                except Refusal as refusal:
                    text = f"(refused) {getattr(refusal, 'sentence', refusal)}"
                    self._restore(sid, ended=True)  # as after a refusal the session was given: what the call wrote before it is undone
                    again.done(tool=name, refused=text, completed_by_host=True)
                else:
                    again.done(tool=name, chars=len(str(text)), sha256=hashlib.sha256(str(text).encode("utf-8")).hexdigest(), completed_by_host=True)
            self.completed.append({"n": int(sid[len(prefix):]), "tool": name, "text": str(text)})

    def keep_result(self, sid: str, tool: str, text: str) -> None:
        """The text a write call returned, kept before its step is done (:meth:`undelivered` tells it after a kill)."""
        target = self.tc.role_dir(ROLE) / "host" / "call-results" / f"{sid.rsplit(':', 1)[-1]}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(".part")
        part.write_text(json.dumps({"tool": tool, "text": text}), encoding="utf-8")
        os.replace(part, target)

    def undelivered(self) -> None:
        """The calls of the cut attempt the Host completed and whose results the kill kept from the Curator (the tool
        server's record began them and holds no end of them): told as a call the Host completed is (:data:`COMPLETED`)."""
        if not self.tc.turn_unfinished(ROLE, STAGE) or not hasattr(self.tc, "attempt_rows"):
            return
        rows = self.tc.attempt_rows(ROLE, STAGE)
        returned = sum(1 for row in rows if row.get("op") == "call" and row.get("tool") in self.writes and row.get("handler_called") and not unanswered(row))
        turn = f"turn:{ROLE}:{STAGE}:{self.tc._next_turn(ROLE, STAGE)}"
        events = self.tc.log.read()
        starts = [i for i, event in enumerate(events) if event.get("kind") == "turn_calls_from" and event.get("step") == turn]
        begun: list[str] = []
        for event in events[starts[-1] + 1:] if starts else ():
            if event.get("kind") in ("step_interrupted", "orchestrator_started", "log_repaired"):
                break  # the attempt ends where the restart begins
            if event.get("kind") == "step_started" and str(event.get("step"))[len(f"{PREFIX}call:"):].isdigit() and str(event.get("step")).startswith(f"{PREFIX}call:") \
                    and event["step"] not in begun:  # a call's own step, not one of its episodes
                begun.append(event["step"])
        told = {item["n"] for item in self.completed}
        for sid in begun[returned:]:
            n, step = int(sid.rsplit(":", 1)[-1]), self.tc.log.state().steps.get(sid)
            kept = self.tc.role_dir(ROLE) / "host" / "call-results" / f"{n}.json"
            if n in told or step is None or step.state != "done" or not kept.is_file():
                continue
            result = json.loads(kept.read_text(encoding="utf-8"))
            self.completed.append({"n": n, "tool": result["tool"], "text": result["text"]})

    def message(self, first: bool) -> str:
        count = len(getattr(self.campaign, "tasks", ()) or ()) or self.tc.index
        unresolved = FIRST_UNRESOLVED_READ if methods.value(self.campaign, "curator.unresolved_tasks") == "read" else FIRST_UNRESOLVED
        text = (FIRST if self.final is not None else unresolved).format(index=self.tc.index, count=count) if first else AGAIN
        done = "".join(COMPLETED.format(tool=item["tool"], n=item["n"], text=item["text"]) for item in self.completed)
        done += "".join(f"{told_texts.answer('ended', item['tool'])}\n\n{item['text']}\n\n" for item in self.ended_after({item["n"] for item in self.completed}))
        self.completed = []
        return done + text

    def settle(self) -> None:
        """After a turn: wait for a call of it that still runs (it writes the store, and nothing else of the round may begin
        before it has ended), and keep on record that the next message owes its answer. A stop is read meanwhile: the call's
        step stays open, as after a kill."""
        from friday_one.task import TaskStop

        work = self.long.open() if self.long is not None else None
        if work is None:
            return
        self.tc.log.once(f"{PREFIX}owed:{self.tc._next_turn(ROLE, STAGE)}", lambda: {"n": work.number, "tool": work.tool})
        while not work.done.wait(WAIT_SLICE_S):
            if self.tc.stop_requested():
                raise TaskStop("a stop was asked for while a call of the Curator was in flight", hold=True)
        self.keep_result(self.calls_sid(work.number), work.tool, work.ended())
        self.long.close(work)

    def ended_after(self, told_already: set[int]) -> list[dict[str, Any]]:
        """The answer the turn taken next is owed (:meth:`settle`), read from the records: the same after a kill."""
        owed = self.tc.log.state().outputs(f"{PREFIX}owed:{self.tc._next_turn(ROLE, STAGE)}")
        kept = None if owed is None or owed["n"] in told_already else _read_json(self.tc.role_dir(ROLE) / "host" / "call-results" / f"{owed['n']}.json", None)
        return [] if kept is None else [{"n": owed["n"], "tool": kept["tool"], "text": kept["text"]}]

    def phase_session(self) -> dict[str, Any]:
        from friday_one.task import TurnsUsed

        open_conflicts = conflicts.open_events(self.store, blocking=True)
        # A session that began is gone on with, whatever its calls made of the conflicts: one of them may be unfinished, and its
        # step is put back only where the calls are taken up again (Friday 1.0.1; 1.0 asked for an open conflict alone).
        begun = any(sid.startswith((f"turn:{ROLE}:{STAGE}:", f"{PREFIX}call:")) for sid in self.tc.log.state().steps)
        if self.final is None and not open_conflicts and not begun:
            return {"session": False, "why": "the task is unresolved and no conflict is open"}
        ctx = self.tc.context(ROLE, STAGE, curation=self.curation)
        self.curation.library = self.library()
        tools = self.tools(ctx)
        self.complete_interrupted()
        self.undelivered()
        prefix = f"turn:{ROLE}:{STAGE}:"
        why = "closed"
        while self.tc.turn_unfinished(ROLE, STAGE) or not self.curation.closed():
            if not self.tc.turn_unfinished(ROLE, STAGE) and self.tc.no_progress(ROLE, STAGE):
                why = "no_progress"  # session.turns_without_progress, the one rule of the three stages (TaskContext.no_progress)
                break
            # The message of the turn taken next: a turn taken again gets its own (turn 1: FIRST or FIRST_UNRESOLVED; its first
            # attempt's conversation may never have received it), as the develop and challenge stages tell theirs.
            first = self.tc._next_turn(ROLE, STAGE) == 1
            try:
                self.tc.turn(ROLE, STAGE, self.message(first), tools, system_prompt=system_prompt(self.campaign), case=dossier(self.tc, STAGE, round_=self))
            except TurnsUsed:
                why = "turns_used"
                break
            self.settle()
            if self.curation.closed() and not self.tc.turn_unfinished(ROLE, STAGE):
                break
        if not self.curation.closed():
            self.curation.note({"kind": "closed_by_host", "why": why, "conflicts_left_open": conflicts.left_open(self.store)})
        # The turns of the round as the task's log holds them (a process started again after a kill counts the earlier's).
        taken = len(self.tc.log.state().done_with(prefix))
        return {"session": True, "turns": taken, "ended": "closed" if self.curation.closed() else why}

    # ---------------------------------------------------------------------------------- phase 3
    def reliance_account(self) -> list[dict[str, Any]]:
        """Every reliance control rule V waits on, with the start it is run from or why it cannot be run
        (:func:`friday_one.curation.reliance.owed`): the same records for every order of the same rows."""
        return reliance.owed(self.store, n_ind=self.params.n_ind, finals=self.finals(), has_draft=self.code.has_draft)

    def reliance_owed(self) -> list[dict[str, Any]]:
        """The reliance runs rule V waits on that can be run: a later task's final program entered a version in ``n_ind``
        met runs from two starts, no reliance run of that program is on record, and one of those starts can be rebuilt
        (:mod:`friday_one.curation.reliance` says which is taken). What cannot be run is not passed
        over silently: :meth:`reliance_account` tells it and :meth:`phase_after` records it."""
        owed = []
        for told in self.reliance_account():
            if told["status"] != "owed":
                continue
            record = told["start_record"]
            scene = tuple(record["scene"]) if record["scene"] else None
            owed.append({"entry": told["entry"], "version": told["version"], "draft": self.code.draft(told["version"]), "program": self.program(told["task"]),
                         "start": make_start(record["task"], int(record["seed"]), scene), "entry_on": told["entry_on"]})
        return owed

    def _reliance_told(self, account: Sequence[Mapping[str, Any]], stopped: str | None = None, *, over: str | None = None) -> list[dict[str, Any]]:
        """What became of each control that was owed, read from the store after the phase (not from the order the
        controls were run in): ``run`` with its experiment and outcome; ``refused``, ``not_scored``, ``not_decided`` or
        ``cannot_run`` with its experiment and the reason (:data:`friday_one.curation.reliance.ENDED_WITHOUT`); ``not_started:budget``
        (``not_started`` when the round runs no episode); or why it could not run. The final programs' controls first, those
        of superseded programs on one line (:func:`friday_one.curation.reliance.in_short`). ``over``: why nothing more is
        run, for an account written after the round's runs."""
        told = []
        experiments = [item for item in self.store.experiments() if item.get("registered_in") == self.store.round]
        for item in account:
            line = {key: item[key] for key in ("entry", "version", "task", "program", "start", "starts")} | ({"entry_on": item["entry_on"]} if item["entry_on"] else {})
            if item["status"] != "owed":
                told.append({**line, "status": item["status"], **{key: item[key] for key in ("cause", "others", "endings") if key in item}, "why": item["why"]})
                continue
            ran = [found for found in reliance.of_program(experiments, item["entry"], item["task"], item["program"]) if found["version"] == item["version"]]
            if ran and ran[-1].get("outcome") is None and (ended := reliance.ended_without(ran[-1])) is not None:
                told.append({**line, "status": ended[0], "experiment": ran[-1]["id"], "outcome": None, "why": ended[1]})
            elif ran:
                told.append({**line, "status": "run", "experiment": ran[-1]["id"], "outcome": ran[-1].get("outcome"),
                             **({} if ran[-1].get("outcome") is not None else {"why": "no valid run"})})
            elif over is not None:
                told.append({**line, "status": "not_started", "why": over})
            elif self.gate is None:
                told.append({**line, "status": "not_started", "why": "the round runs no episode"})
            elif self.allowance.left() < 1:
                told.append({**line, "status": "not_started:budget", "why": "the round had no episode left for it", "episodes_left": self.allowance.left()})
            else:
                told.append({**line, "status": "not_started", "why": stopped or "the control was not run", "episodes_left": self.allowance.left()})
        return reliance.in_short(told)

    def sweep_candidates(self) -> list[dict[str, Any]]:
        """Zero-token sweeps of the tasks' final programs from gate-pool starts not on record for them, in the order of the index."""
        finals = self.finals()
        programs: dict[str, dict[str, Any]] = {}
        on_record: dict[str, set[str]] = {}
        for _name, info in self.store.ingested().items():
            on_record.setdefault(str(info.get("program")), set()).add(str(info.get("start")))
        for task, bundle in finals.items():
            program = str(bundle.get("bundle_hash"))
            starts = [start_key(start) for start in gate_pool(self.campaign, task) if start_key(start) not in on_record.get(program, set())]
            if starts:
                programs[program] = {"task": task, "starts": starts}
        found = []
        for item in index.sweeps(self.store, programs):
            entry = self._sweep_entry(item["program"], item["task"], item["start"])
            if entry is None:
                continue
            found.append({"index": item["index"], "entry": entry["id"], "version": entry["version"], "task": item["task"], "program": self.program(item["task"]),
                          "start": start_of(item["start"], gate_pool(self.campaign, item["task"])), "library": None})
        return [item for item in found if item["start"] is not None]

    def _sweep_entry(self, program: str, task: str, start: str) -> dict[str, Any] | None:
        best = None
        for entry in self.store.entries():
            record = self.store.current_version(entry["id"])
            if record is None or record["status"] != "published":
                continue
            rows = self.store.rows(entry["id"], record["version"])
            if not any(row.get("program") == program and row["claim"] == "executes" and row["polarity"] == "+" for row in rows):
                continue
            if any(row["task"] == task and row.get("start") == start for row in rows):
                continue
            value = index.exposure(self.store, entry["id"], record["version"]) * index.uncertain(self.store, entry["id"], record["version"])
            if best is None or value > best[0]:
                best = (value, {"id": entry["id"], "version": record["version"]})
        return None if best is None else best[1]

    def phase_after(self) -> dict[str, Any]:
        with self.host_step(f"{PREFIX}host:after", task=self.tc.task) as step:
            if not step.done_already:
                told: dict[str, Any] = {"reliance": [], "sweeps": [], "episodes_left": self.allowance.left()}
                account = self.reliance_account()
                if self.gate is not None:
                    try:
                        told = self.gate.after_session(self.reliance_owed(), [])
                        if self.params.sweeps > 0:
                            states.derive_all(self.store, params=self.state_params)
                            told["sweeps"] = self.gate.sweep(self.sweep_candidates()[:self.params.sweeps])
                    except OutOfEpisodes as stopped:
                        told["stopped"] = str(stopped)
                states.derive_all(self.store, params=self.state_params)
                step.done(reliance=[{**{k: item.get(k) for k in ("outcome", "experiment", "relied")}, **({"status": item["status"]} if item.get("status") else {})} for item in told.get("reliance") or ()],
                          sweeps=len(told.get("sweeps") or ()), stopped=told.get("stopped"), reliance_owed=self._reliance_told(account, told.get("stopped")))
        return dict(step.outputs or {})

    def _allocated(self) -> dict[str, Any]:
        """What the round's record says of its allocation: nothing under the rule of 1.0."""
        if self.params.skill_episodes == "allowance":
            return {"skill_allowance": {"limit": self.allowance.extra, "spent": max(0, self.allowance.spent - self.limit)}}
        return {"for_waiting_skills": self.allowance.skills} if self.params.skill_episodes == "reserve" else {}

    # ---------------------------------------------------------------------------------- phase 4
    def phase_release(self, summary: Mapping[str, Any]) -> dict[str, Any]:
        from friday_agent import library as library_code
        from friday_one.curation import view

        with self.host_step(f"{PREFIX}release", task=self.tc.task) as step:
            if not step.done_already:
                states.derive_all(self.store, params=self.state_params)
                offered = offered_entries(self.store)
                record: dict[str, Any] | None = None
                package = None
                # A release whenever a card would differ from the last release's (view.actor_card: contract, scope and its
                # marks, state, label, version, catalog), or the entries offered differ; the decision reads those cards.
                n = int(self.tc.index)
                existed = any(item["version"] == f"L{n}" for item in library_code.versions(self.library_root)) if self.library_root.exists() else False
                told = view.release(self.store, n, code=self.code, workshop=self.workshop, root=self.library_root, task=self.tc.task, offered=offered, if_changed=True,
                                    summary=self.tc.campaign.method("library.retrieval") == view.STRUCTURED)
                if told.get("released"):
                    record = told
                    if existed and record.get("library_version") != f"L{n}":  # written before a kill: L<n> is the one on disk
                        record = {**record, "library_version": f"L{n}", "path": str(self.library_root / f"L{n}" / library_code.PACKAGE_DIR)}
                    package = self._register(n, Path(record["path"]))
                tokens = self.round_tokens()
                rounds = _read_json(self.notes_dir / "rounds.json", [])
                rounds = [line for line in rounds if line.get("round") != self.tc.task] + [{"round": self.tc.task, "limit": self.limit, "spent": self.allowance.spent, **tokens, **self._allocated()}]
                _write_json(self.notes_dir / "rounds.json", rounds)
                closing = next((line for line in reversed(self.curation.notes()) if line.get("kind") in ("closed", "closed_by_host")), None)
                # The conflicts the closing left open, as its record has them; a round that opened no session has no closing: those open now.
                left = conflicts.left_open(self.store) if closing is None else closing.get("conflicts_left_open")
                step.done(release=None if record is None else int(record["n"]), library_version=None if record is None else record.get("library_version"),
                          path=None if record is None else record.get("path"), package=package,
                          offered=[{k: item.get(k) for k in ("entry", "name", "version", "state", "label", "visible")} for item in told.get("offered") or ()],
                          changes=_plain(told.get("changes") or []), not_offered=_plain(told.get("not_offered") or []),
                          funnel=_plain({**((closing or {}).get("funnel") or self._funnel()), **({} if left is None else {"conflicts_left_open": left})}), candidates=_plain(self._candidates()), episodes=self.allowance.state(),
                          controls_reused=list(self.episodes.reused), tokens=tokens,
                          record={"asked": self.episodes.record if self.episodes.takes_record else None, "not_lean": self.episodes.not_lean}, **_plain(dict(summary)))
        return dict(step.outputs or {})

    def round_tokens(self) -> dict[str, int]:
        """The round's tokens, read from the task's log: its Curator turns (``turns``) and their budget and full tokens
        (``budget_tokens``, ``full_tokens``: budget tokens and cache reads). The round's total, never split between the
        items it closed (``rounds.json`` and the ``curate:release`` step keep it). A turn's attempt a kill ended has no
        outputs: its tokens are in the sessions ledger only."""
        done = [outputs for _sid, outputs in self.tc.log.state().done_with(f"turn:{ROLE}:{STAGE}:")]
        return {"turns": len(done), "budget_tokens": sum(int(outputs.get("budget_tokens") or 0) for outputs in done),
                "full_tokens": sum(int(outputs.get("full_tokens") or 0) for outputs in done)}

    def _register(self, n: int, path: Path) -> dict[str, Any] | None:
        """``<tag>-l<n>``: the release as a package an Actor's session is handed (as L0 is ``<tag>-l0``)."""
        from friday_agent import development
        from friday_agent.rehearsal import Places

        tag = re.sub(r"[^a-z0-9-]+", "-", str(getattr(self.campaign, "tag", "") or "f1").lower()).strip("-") or "f1"
        where = Places(root=Path(self.campaign.run_root), config=Path(self.campaign.dir) / "config-not-used")
        label = f"{tag}-l{n}"
        target = where.host_only / "dev" / "packages" / label
        if not (target / "registration.json").is_file():
            development.register_package(where, label, path, by="host", note=f"library version L{n}, released after task {self.tc.index} (friday_one.stage_curate)",
                                         tool_names=self.tool_names_of(self.tc.task))
        told = _read_json(target / "registration.json", {})
        return {"label": label, "name": told.get("name"), "manifest_sha256": told.get("manifest_sha256"), "model_entries_sha256": told.get("model_entries_sha256"),
                "shared": told.get("shared_skills") or []}

    def _candidates(self) -> dict[str, Any]:
        """Where each candidate of the store stopped (:func:`friday_one.curation.metrics.candidates`): counts and reasons by
        class; the items other than units never taken up."""
        from friday_one.curation import metrics

        told = metrics.candidates(self.store, states.derive_all(self.store, write=False, params=self.state_params))
        return {"counts": told["counts"], "reasons": told["reasons"], "never_discovered_by_kind": told["never_discovered_by_kind"],
                "items": [{key: item[key] for key in ("item", "kind", "class", "reason")} for item in told["items"]],
                "stopped": {key: value for key, value in told["stopped"].items() if key != "items"}}

    def _funnel(self) -> dict[str, Any]:
        log = self.store.round_log(self.store.round)
        from friday_one.curation import metrics

        registered = [told for told in self.store.experiments() if told.get("registered_in") == self.store.round]
        experiments = [told for told in registered if not metrics.ran_nothing(told)]
        not_run = Counter(f"not_run:{word}" for told in registered if (word := gate_end.why_not_run(told)) is not None)
        return {"units_disposed": sum(1 for line in log if line.get("op") == "dispose"), "entries_made": sum(1 for line in log if line.get("op") == "create_entry" and line.get("by") == "curator"),
                "experiments": {kind: sum(1 for told in experiments if told["kind"] == kind) for kind in sorted({told["kind"] for told in experiments})},
                "refused_for_budget": sum(1 for told in registered if metrics.refused_for_budget(told)), **dict(sorted(not_run.items())),
                "published": sum(1 for line in log if line.get("op") == "publish_version"), "episodes": self.allowance.state()}


# ================================================================================================ the stage
def run(tc: Any, final_bundle_or_None: Mapping[str, Any] | None, *, freeze: Callable[[Path, str], Mapping[str, Any]] | None = None,
        reader: Callable[..., Any] | None = None, read_verdict: Callable[[Any], Any] | None = None, params: GateParams | None = None) -> dict[str, Any]:
    """The curation round after ``tc``'s task (see the module's text): ``{"release": n | None, "funnel": {...}, ...}``.

    ``freeze``: freezes a session directory under a label (default ``tc.freeze``; none: the round runs no episode).
    ``reader``: what a run shows of an entry (default :class:`friday_one.curation.gate.RecordReader`). ``read_verdict``:
    the verdict of a run that a kill left unscored (default the episodes' own). ``params``: the gate's parameters
    (default from ``quotas.curator``).
    """
    done = tc.log.state().outputs(f"{PREFIX}release")
    if done is not None:
        return dict(done)
    round_ = Round(tc, final_bundle_or_None, freeze=freeze, reader=reader, read_verdict=read_verdict, params=params)
    round_.setup()
    host = round_.phase_host()
    session = round_.phase_session()
    task_order.ask(round_)
    round_.settle()
    after = round_.phase_after()
    return round_.phase_release({"resolved": round_.final is not None, "host": host, "session": session, "after": after})


def dossier(tc: Any, stage: str = STAGE, *, round_: Round | None = None) -> str:
    """What a fresh start of the Curator's conversation is given (``case.md``): the round, what is owed, what is ready,
    the round's own record so far and the budget left. Nothing in it names a held-back start or a confirmation run."""
    store = tc.store if round_ is None else round_.store
    lines = [f"# Curation round after task {tc.index}: {tc.task}", "", f"Stage: {stage}. Turns used in this round: {tc.turns_used(ROLE)} of {tc.campaign.turns_allowed(ROLE)}.", ""]
    if store is None:
        return "\n".join(lines + ["The store is not open yet: `worklist` tells what is owed."])
    resolved = round_.final is not None if round_ is not None else True
    owed = [unit["ref"] for unit in store.units(tc.task) if unit["kind"] == "skill" and not unit.get("disposition")] if resolved and tc.task in store.tasks() else []
    blocking = conflicts.open_events(store, blocking=True)
    lines += ["## Owed", ""]
    nothing = ("- nothing of this task is owed a disposition: it ended without an accepted program" if methods.value(tc.campaign, "curator.unresolved_tasks") == "read"
               else "- nothing of this unresolved task is examined")
    lines += [f"- the skill {ref} has no disposition" for ref in owed] or ["- no skill of this task is owed a disposition" if resolved else nothing]
    lines += [f"- conflict {event['id']} ({event['kind']}) on {event.get('entry')}" for event in blocking]
    lines.append("")
    lines += ["## This round so far", ""]
    log = store.round_log(store.round)
    for op in ("dispose", "state_hypothesis", "create_entry", "add_version", "publish_version", "reject_version"):
        count = sum(1 for line in log if line.get("op") == op)
        if count:
            lines.append(f"- {op}: {count}")
    if lines[-1] == "":
        lines.append("- nothing written yet")
    if round_ is not None and getattr(round_, "allowance", None) is not None:
        lines += ["", f"Episodes of this round: {round_.allowance.left()} left of {round_.allowance.limit}."]
    lines += ["", "Call `worklist` first: it tells what is owed, what is ready and the budget left."]
    return "\n".join(lines)
