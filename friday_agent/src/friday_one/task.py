"""What a stage of one task is given: :class:`TaskContext` (design §4 and §9; B §3).

A stage (``stage_develop``, ``stage_challenge``, ``stage_curate``) is ``run(tc, ...)``: every effect inside it goes
through ``tc.log.once(...)`` or ``tc.log.step(...)``, so that calling ``run`` again after a kill goes on where it
stopped. The task's log is its own (``<task dir>/events.jsonl``): step ids are the stage's to choose, unique in the task.

``tc.turn(role, stage, message, tools, system_prompt=...)`` is the one way a stage speaks to a role. It is one step of
the log (``turn:<role>:<stage>:<n>``) and does, in order: the stop and usage checks; the role's turn ceiling; the
recovery line when the previous attempt of the step died; the leak scan of the message and of the dossier when they
are bound for the Actor (the Proposer's words: :func:`friday_one.questions.words`, checked by
:func:`friday_agent.learning_cycle.leaks`); the quota state of the conversation restored
(``tools.load_accounts(conversation.accounts())``); ``sessions.run_turn`` with the dossier, which the session sends
when its fixed rule (design §4, ``sessions.next_start``) starts the turn afresh. A turn whose tools did not connect
stops the task for the operator.

The usage line (:mod:`friday_one.usage`): before the turn the guard reads the newest reading on file; inside it the
session ends the client at the first reading over a line (``ended == "usage_hold"``). Either way the task holds
(``TaskStop("usage_hold: ...", hold=True)``): the step is left unfinished (``step_failed``), so the stage takes the same
turn again when the machine is started again, which continues the same conversation; a held attempt is recorded as
``turn_held`` and is not counted among the role's turns (its tokens are counted to its stage). A reading that says paid
extra usage is drawn on also halts the campaign (``halted``), which the operator clears.
"""

from __future__ import annotations

import dataclasses
import hashlib
import inspect
import json
import re
import shutil
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one import recovery
from friday_one.config import Campaign
from friday_one.context import RoleContext
from friday_one.events import EventLog

ROLES = ("actor", "proposer", "curator")
SEAL_HIT = "seal_hit"
#: The tool of each role that reads what is on record (the Proposer and the Curator have no ``status``).
RECORD_TOOL = {"actor": "status", "proposer": "history", "curator": "worklist"}
_RECOVERY = ("The Host restarted while your previous turn was running; it is taken again now. What a call the restart cut did, if "
             "anything, and what it charged are on record: `{record}` tells it.\n\n")
_HELD = ("Your previous turn was stopped by the Host at the subscription's usage line before it finished; it is taken again now. "
         "Anything you started in it that did not finish is not counted; `{record}` tells what is on record.\n\n")
_CUT = "Your call `{tool}` (call {seq}) was cut by the restart.\n\n"
RECOVERY = _RECOVERY.format(record=RECORD_TOOL["actor"])  # the Actor's texts
HELD = _HELD.format(record=RECORD_TOOL["actor"])
TURN_HELD = "turn_held"
TURN_CALLS_FROM = "turn_calls_from"  # one per attempt of a turn: where the tool server's record of it begins (events.RESTART_KINDS)
FRESH = ("This conversation starts afresh from the Host's dossier, in /work/dossier-{n}: read case.md there first. Your own notes are in "
         "/work/notes.md and your files in /work/out.\n\n")


class TaskStop(Exception):
    """The task cannot go on now. ``hold``: a usage hold or a stop asked for (the machine stops and is started again later);
    otherwise the operator reads ``reason`` first (the machine halts)."""

    def __init__(self, reason: str, *, hold: bool = False) -> None:
        super().__init__(reason)
        self.reason, self.hold = reason, hold


class TurnsUsed(Exception):
    """The role's turns of this task are used (``budgets.turns_per_task``), or the budget tokens of its stage
    (``budgets.stage_tokens``, :meth:`friday_one.config.Campaign.stage_tokens`): the stage closes as its rules say."""


class Seal:
    """The Proposer's words of this task, and the check of what is bound for the Actor (``leaks``' rule: case ignored,
    texts of four characters or more)."""

    def __init__(self, words: Callable[[], Sequence[str]], on_hit: Callable[[int, str], None] | None = None) -> None:
        self._words, self._on_hit = words, on_hit

    def words(self) -> list[str]:
        return sorted({text.strip() for text in self._words() if isinstance(text, str) and len(text.strip()) >= 4})

    def scan(self, text: str) -> list[str]:
        lowered = str(text).lower()
        hits = [word for word in self.words() if word.lower() in lowered]
        if hits and self._on_hit is not None:
            self._on_hit(len(hits), str(text))
        return hits

    def check_dir(self, directory: Path) -> list[str]:
        from friday_agent.learning_cycle import leaks

        words = self.words()
        return list(leaks(directory, words)) if words else []


@dataclasses.dataclass
class TaskContext:
    """One task of the campaign, as a stage sees it.

    ``run_turn``: the session's turn (default :func:`friday_one.sessions.run_turn`; tests give a stand-in of the same
    signature). ``frames_of(role, host_dir)``: the role's frame store (default :class:`friday_one.frames.FrameStore`).
    ``public``: the texts every role is told anyway (the instruction, the public names of things), left out of the seal.
    ``guard``: ``check(campaign) -> None | reason`` before every turn (the usage line). ``library_of(role)``: the
    library a role reads (default the release pinned at ``machine:open``, :meth:`_library`). ``channel_root``: where a
    conversation's socket directory is when its own is too deep for a unix socket (default ``/tmp``).
    """

    campaign: Campaign
    task: str
    index: int
    dir: Path
    log: EventLog
    episodes: Any
    sessions_ledger: Any = None
    episodes_ledger: Any = None
    store: Any = None
    library_root: Path | None = None
    run_turn: Callable[..., Any] | None = None
    frames_of: Callable[[str, Path], Any] | None = None
    library_of: Callable[[str], Any] | None = None
    public: Callable[[], Sequence[str]] | None = None
    guard: Any = None
    campaign_log: EventLog | None = None
    channel_root: Path | None = None
    clock: Callable[[], float] = time.time
    _frames: dict[str, Any] = dataclasses.field(default_factory=dict, repr=False)

    # ------------------------------------------------------------------ places
    @property
    def T(self) -> str:
        return f"T{self.index}"

    @property
    def instruction(self) -> str:
        return self.campaign.instruction(self.task)

    def role_dir(self, role: str) -> Path:
        if role not in ROLES:
            raise ValueError(f"a role is one of {ROLES}")
        return self.dir / role

    def conversation(self, role: str) -> Any:
        """The role's one conversation of this task (``<task dir>/<role>``, workspace ``work``)."""
        from friday_one.sessions import Conversation

        place = self.role_dir(role).resolve()
        return Conversation(role, self.task, place, workspace=place / "work", channel_root=self.channel_root)

    # ------------------------------------------------------------------ the seal
    def proposer_words(self) -> set[str]:
        from friday_one import questions

        public = list(self.public()) if self.public is not None else [self.instruction]
        return questions.words(self.log.read(), self.task, public=public)

    def seal(self, role: str, stage: str) -> Seal:
        return Seal(lambda: sorted(self.proposer_words()), on_hit=lambda hits, text: recovery.seal_hit(self.log, text, task=self.task, role=role, stage=stage, hits=hits))

    def seal_hits(self, role: str, *, since: float | None = None) -> int:
        """The results the seal withheld in the role's conversation, each once also where a restart had a message made again
        (``recovery.seal_hit``); ``since``: those after the operator's word on the earlier ones."""
        return sum(1 for event in self.log.read() if event.get("kind") == SEAL_HIT and event.get("role") == role and not event.get("again")
                   and (since is None or float(event.get("time") or 0.0) > since))

    # ------------------------------------------------------------------ what a role's tools are given
    def context(self, role: str, stage: str, **extra: Any) -> RoleContext:
        """``RoleContext`` of the role's conversation in ``stage``: its frames, the library it reads, and for the Actor the
        seal against the Proposer's words on every tool result (a hit is withheld by the tool and recorded here)."""
        place = self.role_dir(role)
        for part in ("work", "host"):
            (place / part).mkdir(parents=True, exist_ok=True)
        if role not in self._frames:
            if self.frames_of is not None:
                self._frames[role] = self.frames_of(role, place / "host")
            else:
                from friday_one.frames import FrameStore

                self._frames[role] = FrameStore(place / "host" / "frames.jsonl")
            look = self.log.state().outputs("machine:look")
            if role in ("actor", "proposer") and look and look.get("valid"):
                from friday_one.machine import RunRef

                self._frames[role].permit(RunRef.of(look["run"]), look=True)
        library = self.library_of(role) if self.library_of is not None else self._library()
        scan = self.seal(role, stage).scan if role == "actor" else (lambda text: [])
        bind = getattr(self.episodes, "bind", None)
        episodes = bind(role, stage, frames=self._frames[role]) if callable(bind) else self.episodes
        return RoleContext(campaign=self.campaign, role=role, task=self.task, stage=stage, work=place / "work", host=place / "host", events=self.log,
                           episodes=episodes, frames=self._frames[role], library=library, store=self.store if role == "curator" else None, scan=scan,
                           extra={"T": self.T, "index": self.index, **extra})

    def pinned_library(self) -> int | None:
        """The number of the release this task opened with, L(k-1) as ``machine:open`` recorded it; None before the task is open."""
        label = (self.log.state().outputs("machine:open") or {}).get("library")
        found = re.fullmatch(r"L(\d+)", str(label or ""))
        return int(found.group(1)) if found else None

    def _library(self) -> Any:
        """The library every role of this task reads: the release pinned at ``machine:open`` (L(k-1)), never a later one the
        curation of this task releases. L0 is the empty library. A stage run outside the machine (no ``machine:open``) reads
        the last release."""
        if self.store is None or self.library_root is None:
            return None
        from friday_one.curation.view import LibraryView

        n = self.pinned_library()
        if n is None:
            return LibraryView.of(self.store, self.library_root)
        if not any(item.get("n") == n for item in self.store.releases()):
            if n == 0:
                return LibraryView({"n": 0, "label": "L0", "offered": []}, None)
            raise LookupError(f"the release L{n} the task opened with is not in the store")
        return LibraryView.of(self.store, self.library_root, n)

    # ------------------------------------------------------------------ stops
    def stop_requested(self) -> bool:
        """A stop asked for (``python -m friday_one stop``) or a halt not cleared, in the campaign's log."""
        state = (self.campaign_log or self.log).state()
        return state.stop_requested is not None or state.halted is not None

    def stage_tokens_used(self, role: str, stage: str) -> int:
        """Budget tokens (input, cache creation, output) the role's turns of ``stage`` took, every attempt counted."""
        used = 0
        for step in self.log.state().steps.values():
            if step.kind == "turn" and step.inputs.get("role") == role and step.inputs.get("stage") == stage and step.outputs:
                usage = step.outputs.get("usage") or {}
                counted = step.outputs.get("budget_tokens")
                used += int(counted) if type(counted) is int else sum(int(usage.get(key) or 0) for key in ("input_tokens", "cache_creation_input_tokens", "output_tokens"))
        without_step = self._held() + recovery.events_of(self.log, recovery.TURN_CHARGED)
        return used + sum(int(event.get("budget_tokens") or 0) for event in without_step if event.get("role") == role and event.get("stage") == stage)

    def turns_used(self, role: str) -> int:
        """Turns the role started in this task (every attempt counts: a turn that died was started), but for attempts the
        usage line held at their start (``turn_held``) and those for which no client was started (``turn_refused``: the role
        said and did nothing in them), which are taken again."""
        started = sum(step.attempts for sid, step in self.log.state().steps.items() if step.kind == "turn" and step.inputs.get("role") == role)
        without = self._held() + recovery.events_of(self.log, recovery.TURN_REFUSED)
        return started - len({(event.get("step"), event.get("attempt")) for event in without if event.get("role") == role})

    def _held(self) -> list[dict[str, Any]]:
        return [event for event in self.log.read() if event.get("kind") == TURN_HELD]

    def _hold(self, reason: str) -> TaskStop:
        """The stop of a usage hold; paid extra usage also halts the campaign until the operator clears it."""
        from friday_one import usage

        if reason.startswith(usage.EXTRA_USAGE):
            log = self.campaign_log or self.log
            if log.state().halted is None:
                log.append("halted", why=f"usage_hold: {reason}")
        return TaskStop(f"usage_hold: {reason}", hold=True)

    def turn_unfinished(self, role: str, stage: str) -> bool:
        """Whether a turn of the role in ``stage`` was started and not finished (a kill or a failure): a stage takes it
        again (B §3.3: a turn is resumed or started afresh) before it reads what its loop waits for, as
        ``while tc.turn_unfinished(role, stage) or not done(): tc.turn(...)``."""
        prefix = f"turn:{role}:{stage}:"
        return any(sid.startswith(prefix) and step.state != "done" for sid, step in self.log.state().steps.items())

    def attempt_rows(self, role: str, stage: str) -> list[dict[str, Any]]:
        """The tool server's record of the last attempt of the role's unfinished turn in ``stage`` (its rows from where the
        attempt began, :data:`TURN_CALLS_FROM`); [] when there is no unfinished turn or no record."""
        sid = f"turn:{role}:{stage}:{self._next_turn(role, stage)}"
        record = getattr(self.conversation(role), "tools_record", None)
        offsets = [int(event["offset"]) for event in self.log.read() if event.get("kind") == TURN_CALLS_FROM and event.get("step") == sid]
        if not isinstance(record, Path) or not record.is_file() or not offsets:
            return []
        rows = []
        with open(record, "rb") as stream:
            stream.seek(offsets[-1])
            for line in stream.read().decode("utf-8", errors="replace").split("\n"):  # a line ends at a newline alone
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    rows.append(row)
        return rows

    def cut_calls(self, role: str, stage: str) -> list[dict[str, Any]]:
        """The calls of the role's unfinished turn in ``stage`` that its last attempt began and a kill cut (the tool
        server's record holds their ``call_start`` and no ``call``): ``{tool, seq}``, in order; [] when there is none."""
        begun: dict[Any, str] = {}
        for row in self.attempt_rows(role, stage):
            if row.get("op") == "call_start":
                begun[row.get("seq")] = str(row.get("tool"))
            elif row.get("op") == "call":
                begun.pop(row.get("seq"), None)
        return [{"tool": tool, "seq": seq} for seq, tool in begun.items()]

    def turns_without_progress(self, role: str, stage: str) -> int:
        """The role's last done turns of ``stage`` in a row in which no call of a Host tool changed state (:func:`calls_of_turn`,
        read from the tool server's record of each turn). A turn without such a record is not counted either way."""
        prefix = f"turn:{role}:{stage}:"
        done = sorted((int(sid[len(prefix):]), outputs) for sid, outputs in self.log.state().done_with(prefix) if sid[len(prefix):].isdigit())
        count = 0
        for _n, outputs in reversed(done):
            calls = outputs.get("calls")
            if not isinstance(calls, Mapping) or calls.get("changed_state"):
                break
            count += 1
        return count

    def no_progress(self, role: str, stage: str) -> bool:
        """Whether the role made no progress in the registered number of turns in a row (``session.turns_without_progress``):
        the stage ends as its rules say for turns used, with this reason. The one rule of the three stages."""
        limit = int(self.campaign.session.get("turns_without_progress") or 0)
        return limit > 0 and self.turns_without_progress(role, stage) >= limit

    def _next_turn(self, role: str, stage: str) -> int:
        prefix = f"turn:{role}:{stage}:"
        numbers = {int(sid[len(prefix):]): step.state for sid, step in self.log.state().steps.items() if sid.startswith(prefix) and sid[len(prefix):].isdigit()}
        unfinished = sorted(number for number, state in numbers.items() if state != "done")
        return unfinished[0] if unfinished else len(numbers) + 1

    # ------------------------------------------------------------------ the dossier
    def write_dossier(self, role: str, stage: str, n: int, *, case: str | None = None, runs: Mapping[str, Any] | None = None) -> Path:
        """The Host-written dossier a fresh start is given (design §4): ``case.md`` (``case``, the stage's own text of the
        task, budgets left, verdicts and versions; by default what the log holds) and one digest per held run
        (``runs``: name -> digest). Always written, so that a fresh start is never refused for want of one."""
        target = self.role_dir(role) / "work" / f"dossier-{n}"
        if target.exists():
            shutil.rmtree(target)
        (target / "runs").mkdir(parents=True)
        text = case if case is not None else self._default_case(role, stage)
        (target / "case.md").write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
        for name, digest in (runs or {}).items():
            (target / "runs" / f"{name}.json").write_text(json.dumps(digest, sort_keys=True, default=str) + "\n", encoding="utf-8")
        return target

    def _default_case(self, role: str, stage: str) -> str:
        lines = [f"# Task {self.index} of {len(self.campaign.tasks)}: \"{self.instruction}\"", "", f"Stage: {stage}. Turns left in this task: "
                 f"{max(0, self.campaign.turns_allowed(role) - self.turns_used(role))}.", ""]
        if role == "actor":
            verdicts = [event for event in self.log.read() if event.get("kind") == "actor_verdict"]
            if verdicts:
                lines += ["## Verdict runs", "", "| # | stage | run | completed | principle 1 | principle 2 | what followed |", "|---|---|---|---|---|---|---|"]
                for number, event in enumerate(verdicts, 1):
                    words = event.get("principles") or {}
                    lines.append(f"| {number} | {event.get('stage')} | {event.get('run')} | {event.get('completed')} | {words.get('principle_1')} | "
                                 f"{words.get('principle_2')} | {event.get('judgement')} |")
                lines.append("")
            submitted = [event for event in self.log.read() if event.get("kind") == "actor_submission"]
            if submitted:
                lines += ["## Versions submitted, in order", ""] + [f"- {event.get('n')}: {event.get('label')} ({str(event.get('bundle_hash'))[:12]})" for event in submitted]
                lines.append("")
        lines.append("Your own notes: /work/notes.md. Your files: /work/out. `status` tells what is left; the runs you hold are listed by your tools.")
        return "\n".join(lines)

    # ------------------------------------------------------------------ one turn
    def turn(self, role: str, stage: str, message: str, tools: Any, *, system_prompt: str, case: str | None = None, runs: Mapping[str, Any] | None = None,
             phase: str = "development") -> Any:
        """One turn of the role's conversation, as one step of the task's log; its :class:`friday_one.sessions.TurnResult`.

        Raises :class:`TurnsUsed` at the role's ceiling, :class:`TaskStop` on a stop, a hold, sealed words in what is
        bound for the Actor (never sent), the seal's registered number of withheld results, or tools that did not connect.
        """
        n = self._next_turn(role, stage)
        sid = f"turn:{role}:{stage}:{n}"
        done = self.log.state().steps.get(sid)
        if done is not None and done.state == "done":
            return _Recorded(**done.outputs)
        state = (self.campaign_log or self.log).state()
        if state.halted is not None or self.log.state().halted is not None:
            raise TaskStop(str((state.halted or self.log.state().halted).get("why")))
        if state.stop_requested is not None:
            raise TaskStop("a stop was asked for", hold=True)
        if self.guard is not None:
            reason = self.guard.check(self.campaign)
            if reason:
                raise self._hold(reason)
        ceiling = int(self.campaign.session["seal_hits_per_conversation"])
        withheld = f"results were withheld by the seal in the {role}'s conversation"
        if self.seal_hits(role, since=recovery.acknowledged_at(self, withheld)) >= ceiling:
            raise TaskStop(f"{ceiling} {withheld}: the operator reads why")
        if self.turns_used(role) >= self.campaign.turns_allowed(role):
            raise TurnsUsed(f"the {role}'s turns of this task are used")
        left = self.campaign.stage_tokens(role, stage) - self.stage_tokens_used(role, stage)
        if left <= 0:
            raise TurnsUsed(f"the budget tokens of the {role}'s stage {stage} are used")
        budgets = json.loads(json.dumps(self.campaign.budgets))
        budgets["turn_tokens"][role] = min(int(budgets["turn_tokens"][role]), left)  # the turn's own cap, at most what the stage has left
        capped = dataclasses.replace(self.campaign, budgets=budgets)
        if done is not None and done.state in ("interrupted", "failed"):
            held = any(event.get("step") == sid and event.get("attempt") == done.attempts for event in self._held())
            record_tool = RECORD_TOOL.get(role, "status")
            if held:
                message = _HELD.format(record=record_tool) + message
            else:  # the calls the kill cut, unless the stage's message tells them itself
                cut = "".join(_CUT.format(**call) for call in self.cut_calls(role, stage) if f"during your call `{call['tool']}`" not in message)
                message = _RECOVERY.format(record=record_tool) + cut + message
        conversation = self.conversation(role)
        dossier_dir = self.write_dossier(role, stage, self.turns_used(role) + 1, case=case, runs=runs)
        dossier = FRESH.format(n=dossier_dir.name.rsplit("-", 1)[-1]) + (dossier_dir / "case.md").read_text(encoding="utf-8")
        if role == "actor":
            seal = self.seal(role, stage)
            outbox = self.role_dir(role) / "host" / "outbox" / f"{stage}-{n}-a{(done.attempts if done else 0) + 1}"
            outbox.mkdir(parents=True, exist_ok=True)
            (outbox / "message.md").write_text(message, encoding="utf-8")
            found = seal.check_dir(outbox) + seal.check_dir(dossier_dir)
            if found:
                raise TaskStop(f"sealed words of the Proposer in what is bound for the Actor ({sid}): nothing was sent ({len(found)} finding(s))")
        accounts = conversation.accounts() if hasattr(conversation, "accounts") else None
        if accounts and hasattr(tools, "load_accounts"):
            tools.load_accounts(accounts)
        run_turn = self.run_turn
        if run_turn is None:
            from friday_one.sessions import run_turn as real

            def run_turn(conversation: Any, message: str, tools: Any, campaign: Any, **options: Any) -> Any:
                return real(conversation, message, tools, campaign, ledger=self.sessions_ledger, **options)

        with self.log.step(sid, kind="turn", role=role, stage=stage, n=n) as step:
            if not step.done_already:
                record = getattr(conversation, "tools_record", None)
                if isinstance(record, Path):  # where this attempt's calls begin; the turn's are read from its first attempt's
                    self.log.append(TURN_CALLS_FROM, step=sid, attempt=step.attempt, offset=record.stat().st_size if record.is_file() else 0,
                                    rows=_takes(run_turn, "step_attempt"))
                staged = {name: value for name, value in (("stage", stage), ("step", sid), ("step_attempt", step.attempt)) if _takes(run_turn, name)}
                try:
                    result = run_turn(conversation, message, tools, capped, system_prompt=system_prompt, dossier=lambda: dossier, phase=phase, **staged)
                except Exception:
                    recovery.settle_turns(self)  # what the attempt used is counted to its stage, though its step fails
                    raise
                outputs = {"stage": stage, **_outputs(result, message)}
                begun = next((int(event["offset"]) for event in self.log.read() if event.get("kind") == TURN_CALLS_FROM and event.get("step") == sid), 0)
                outputs["calls"] = calls_of_turn(record, begun, tools) if isinstance(record, Path) else None
                if outputs["ended"] == "usage_hold":
                    reason = str((result.get("usage_hold") if isinstance(result, Mapping) else getattr(result, "usage_hold", None)) or "the usage line")
                    self.log.append(TURN_HELD, step=sid, role=role, stage=stage, attempt=step.attempt, reason=reason, budget_tokens=outputs["budget_tokens"],
                                    session_id=outputs["session_id"])
                    raise self._hold(reason)  # the step fails, unfinished: the turn is taken again
                step.done(**outputs)
        outputs = step.outputs
        if outputs.get("tools_connected") is False:
            raise TaskStop(f"the Host's tools did not connect in {sid}: the task stops here (no file-tools-only fallback is built)")
        return _Recorded(**outputs)


@dataclasses.dataclass
class _Recorded:
    """A turn as the log keeps it (the fields of :class:`friday_one.sessions.TurnResult` the machine reads)."""

    ended: str
    usage: dict[str, Any] | None = None
    context_tokens: int | None = None
    last_request_at: float | None = None
    session_id: str | None = None
    interrupted: bool = False
    start_mode: str | None = None
    start_reason: str | None = None
    budget_tokens: int | None = None
    full_tokens: int | None = None
    stage: str | None = None
    tools_connected: bool | None = None
    wall_s: float | None = None
    external_s: float | None = None
    text_sha256: str | None = None
    message_sha256: str | None = None
    response_limit_hits: int = 0
    compactions: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    calls: dict[str, Any] | None = None


def _takes(function: Any, name: str) -> bool:
    try:
        parameters = inspect.signature(function).parameters
    except (TypeError, ValueError):
        return False
    return name in parameters or any(item.kind is inspect.Parameter.VAR_KEYWORD for item in parameters.values())


def _outputs(result: Any, message: str) -> dict[str, Any]:
    """What a turn's step keeps (with its ``stage``): the turn's result, its budget tokens (``budget_tokens``) and full
    tokens (``full_tokens``: budget tokens and cache reads), read from its usage."""
    def get(name: str) -> Any:
        return result.get(name) if isinstance(result, Mapping) else getattr(result, name, None)

    usage = get("usage")
    budget, full = get("budget_tokens"), None
    if isinstance(usage, Mapping):  # as :meth:`TaskContext.stage_tokens_used` reads a usage: a field not there counts 0
        counted = sum(int(usage.get(key) or 0) for key in ("input_tokens", "cache_creation_input_tokens", "output_tokens"))
        budget = counted if type(budget) is not int else budget
        full = budget + int(usage.get("cache_read_input_tokens") or 0)
    text = get("text")
    return {"ended": str(get("ended")), "usage": get("usage"), "context_tokens": get("context_tokens"), "last_request_at": get("last_request_at"),
            "session_id": get("session_id"), "interrupted": bool(get("interrupted")), "start_mode": get("start"), "start_reason": get("start_reason"),
            "budget_tokens": budget, "full_tokens": full, "tools_connected": get("tools_connected"), "wall_s": get("wall_s"), "external_s": get("external_s"),
            "text_sha256": None if text is None else hashlib.sha256(str(text).encode("utf-8")).hexdigest(),
            "message_sha256": hashlib.sha256(message.encode("utf-8")).hexdigest(), "response_limit_hits": int(get("response_limit_hits") or 0),
            "compactions": [dict(item) for item in get("compactions") or ()]}


#: Tools that change no state of the Host and still count as progress: the Actor's ``check`` of its own files.
PROGRESS_THOUGH_READ_ONLY = frozenset({"check"})


def calls_of_turn(record: Path | None, begun: int, tools: Any) -> dict[str, Any] | None:
    """What the tool server recorded of one turn (the ``call`` lines of ``record`` from byte ``begun``, the start of the
    turn's first attempt): ``{changed_state, tools}``, whether a call changed state and the tools whose calls did. A call
    changed state when it ended ``ok`` with its handler called and its tool is not read-only (``readOnlyHint`` of the tool
    set's annotations: queries are not progress), or is one of :data:`PROGRESS_THOUGH_READ_ONLY`. A turn taken again after
    a kill is read with what its earlier attempts did, so that a turn is never read twice; a call a kill cut in its
    handler (a ``call_start`` line and no ``call`` line of it) is read as one that changed state, when its tool may (what
    it did is the Host's record, which the call's line never reached). None when no record is kept."""
    if record is None or not record.is_file():
        return None

    def read_only(name: str) -> bool:
        try:
            told = tools.tool(name)
        except Exception:  # noqa: BLE001 - a tool the set does not name changed nothing of the Host's
            return True
        return told is None or bool((getattr(told, "annotations", None) or {}).get("readOnlyHint"))

    names: set[str] = set()
    cut: dict[Any, str] = {}  # calls begun and not ended, by their number in the server that took them

    def changes(name: str) -> bool:
        return name in PROGRESS_THOUGH_READ_ONLY or not read_only(name)

    with open(record, "rb") as stream:
        stream.seek(begun)
        for line in stream.read().decode("utf-8", errors="replace").split("\n"):  # a line ends at a newline alone
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict):
                continue
            if row.get("op") == "call_start":
                if row.get("seq") in cut:  # a new attempt's server numbers its calls again: the earlier one was cut
                    earlier = cut.pop(row.get("seq"))
                    if changes(earlier):
                        names.add(earlier)
                cut[row.get("seq")] = str(row.get("tool"))
                continue
            if row.get("op") != "call":
                continue
            cut.pop(row.get("seq"), None)
            name = str(row.get("tool"))
            if row.get("outcome") == "ok" and row.get("handler_called") and changes(name):
                names.add(name)
    names.update(name for name in cut.values() if changes(name))
    return {"changed_state": bool(names), "tools": sorted(names)}


def task_dir(campaign: Campaign, index: int) -> Path:
    """Where task ``index`` (1-based, in the campaign's order) keeps its log, conversations and records."""
    return campaign.dir / "tasks" / f"T{index}"
