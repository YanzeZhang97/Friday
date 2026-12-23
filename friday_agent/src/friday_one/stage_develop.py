"""The ``develop`` stage of a task and the Actor's challenge turn: the Host's side of the Actor's one conversation
(design §4, §5; B §3, §6).

:func:`run` is the first program. The Actor's tools of the stage are its own (:mod:`friday_one.tools_actor`), the
perception tools with ``probe`` (:mod:`friday_one.tools_perception`, charged to the stage's observation queries) and the
library's when the task reads one (:func:`friday_one.curation.view.register_library_tools`). The first message is the
start text (:func:`friday_one.tools_actor.start_text`); every later one is either the results of the Actor's runs that
finished after its turn ended (tickets, as their tool would have given them) or one fixed sentence: what is left, and
that the stage ends by ``submit``. Nothing else is ever told: no Host judgement beyond what a tool result holds, no
advice. The stage ends when the tool state says so (``frozen``, or ``stopped`` after the last verdict run), or when the
Actor's turns or the stage's tokens are used (``stopped``); a stop or a hold passes upward (:class:`friday_one.task.TaskStop`).

:func:`run_challenge_turn` is one challenge revision (stage ``challenge-<k>``): the Actor is handed the new run of its
frozen program under its neutral name with its registered verdict, revises within the challenge allowance, and
``submit`` freezes the revision; the retest set is the challenge stage's (:mod:`friday_one.stage_challenge`).

:func:`dossier` is ``case.md`` of a fresh start (design §4): the task, budgets left, the verdicts, the versions and what
changed between them, the files now, the Actor's own notes, the runs it holds (one digest each beside it), and the task
text it was started with.

Resumable: every message is a step of the task's log (``<stage>:message:<n>``, its tickets named), every turn is
``tc.turn``'s step, and the end is a step (``<stage>:end``) whose outputs are what the stage returns; calling a function
again after a kill goes on where it stopped, and a turn that was killed is taken again before anything else is read.
"""

from __future__ import annotations

import hashlib
import json
import re
import types
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent.skill_instance import REFERENCE_KEYS
from friday_agent.skill_package import SHARED
from friday_one import host_changes, submissions, tools_actor, tools_perception
from friday_one import proposer_texts as texts
from friday_one.channel import ToolSet
from friday_one.proposer_texts import OTHER_RUN, OTHER_RUNS
from friday_one.task import TaskStop, TurnsUsed
from friday_one.toolserver import Budget

ROLE = "actor"
STAGE = "develop"
OUT = "out"  # the Actor's files: /work/out (design B §2.2); its notes: /work/notes.md
PRINCIPLES_VERSION = 2
WAIT_SLICE_S = 1.0  # how often a stop is read while a run of the Actor is in flight between turns
NOTES_CHARS = 8_000
LEFT = ("Your turn ended and this stage is still open. Left in it: {practice_runs} practice runs, {control_steps} control steps "
        "and {verdict_runs} {verdicts}. The stage ends by `submit`.")
RESULTS = "Results of your runs that finished after your turn ended:\n\n"
COMPLETED = "The Host restarted during your call `{tool}` (call {n}). It completed the call; its result follows.\n\n"
NEW_RUN = "A new run of your frozen program is on record: `{run}`."
CHALLENGE = (NEW_RUN + " Its registered verdict: completed {completed}, principle 1 "
             "{principle_1}, principle 2 {principle_2}. You hold it now: `run_view` reads its record, `look` its frames "
             "(`run:{run}@<step>`), and `practice` starts from its start with `start` `{run}`.\n\n"
             "This stage is a revision of your program. {budgets} `submit` needs `expect` and `change` (what failed, the runs or "
             "frames that show it, and what you changed). The stage ends by `submit`.")


# ------------------------------------------------------------------------------------------------ the first program
def run(tc: Any, *, hasher: Callable[[Any], str] | None = None) -> dict[str, Any]:
    """The ``develop`` stage: ``{"outcome": "frozen" | "stopped", "bundle": {...} | None, "verdicts": [...]}``.

    ``bundle`` (when frozen): ``session_dir``, ``label``, ``bundle_hash`` of the version the verdict accepted, and the
    verdict ``run``. ``verdicts``: the tool state's, in order. ``hasher``: the freeze's bundle hash (tests; default the
    Host's, ``development.bundle_hash_of_plan``).
    """
    end = f"{STAGE}:end"
    known = _done(tc, end)
    if known is not None:
        return known
    talk = _Conversation(tc, STAGE, {"freeze": _freezer(tc, hasher)})
    why = talk.converse(lambda ctx, tools: tools_actor.start_text(ctx, tools)[1])

    def ending() -> dict[str, Any]:
        state = tools_actor.load_state(talk.ctx)
        bundle = _frozen_bundle(state) if tools_actor.closed(state) == "frozen" else None
        return {"outcome": "frozen" if bundle is not None else "stopped", "bundle": bundle, "verdicts": _verdicts(state),
                "invalid_verdict_runs": int(state["invalid_verdict_runs"]), "ended_by": why}

    return tc.log.once(end, ending, role=ROLE, stage=STAGE)


# ------------------------------------------------------------------------------------------------ a challenge revision
def run_challenge_turn(tc: Any, k: int, trial_run: Any, verdict: Any, *, hasher: Callable[[Any], str] | None = None, stage: str | None = None,
                       others: Sequence[tuple[Any, Any]] = (), account: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The Actor's challenge revision ``k`` after ``trial_run`` (a run of its frozen program, named neutrally) and its
    registered ``verdict``: ``{"outcome": "submitted" | "stopped", "bundle": {...} | None, "handed": name,
    "code_changed", "scope_changed", "changed", "ended_by"}``. ``stage``: ``challenge-<k>`` by default; the machine's
    late revision is the stage ``late-<k>`` (the run from the ordinary start), with the same quotas, token ceiling and
    fixed message.

    The run is handed to the Actor (it holds it from now on) and named in one fixed message with its verdict, and no word
    of the Proposer. The allowance is the campaign's challenge revision (practice runs, control steps, observation
    queries) and one submission, which is frozen and not run here: the retest set is the challenge stage's.
    ``others`` (option ``proposer.failures_account``): further runs of the same program with their registered verdicts, handed
    in the same way and named in the same message. ``account`` (``stage_challenge._account``): that the run is of a revision that was
    not taken; under the option ``proposer.revision_account`` also what the Host changed in the runs and what became of that revision.
    ``code_changed`` / ``scope_changed`` compare the revision with the version ``trial_run`` ran (found by its bundle
    hash among the Actor's submissions; None when it is not found).
    """
    stage = stage or f"challenge-{int(k)}"
    if not re.fullmatch(r"(challenge|late)-\d+", stage):
        raise ValueError("a revision after a counterexample is the stage challenge-<k> or late-<k>")
    end = f"{stage}:end"
    name, directory, start = _handed(trial_run)
    for sid in (f"{stage}:handed", end):
        given = (_done(tc, sid) or {}).get("run" if sid != end else "handed")
        if given not in (None, name):  # the stage's tool state and the machine's charges are of one revision: a number is used once
            raise ValueError(f"challenge revision {k} was given {given}, not {name}: a revision's number is used once")
    known = _done(tc, end)
    if known is not None:
        return known
    talk = _Conversation(tc, stage, {"freeze": _freezer(tc, hasher)})
    tc.log.once(f"{stage}:handed", lambda: _hand(talk.ctx, name, directory, start, ran=_version_of(tc, talk.ctx, trial_run), valid=_get(verdict, "valid")),
                role=ROLE, stage=stage, run=name)
    beside = [(_handed(run), _words(told)) for run, told in others]
    for ((other, where, begun), _said), (other_run, other_verdict) in zip(beside, others, strict=True):
        tc.log.once(f"{stage}:handed:{other}", lambda other=other, where=where, begun=begun, other_run=other_run, other_verdict=other_verdict: _hand(
            talk.ctx, other, where, begun, ran=_version_of(tc, talk.ctx, other_run), valid=_get(other_verdict, "valid")), role=ROLE, stage=stage, run=other)
    talk.permit()
    words = _words(verdict)

    def opening(ctx: Any, tools: ToolSet) -> str:
        told = [CHALLENGE.format(run=name, budgets=tools_actor.budgets_text(tc.campaign, stage), **words)]
        if (account or {}).get("of_it"):  # the version not taken is not the frozen program
            told = [told[0].replace(NEW_RUN.format(run=name), texts.RUN_OF_NOT_TAKEN.format(run=name), 1)]
        if beside:
            told.append("\n".join([OTHER_RUNS, *(OTHER_RUN.format(run=other, **said) for (other, _where, _begun), said in beside)]))
        return "\n\n".join([*told, *_accounted(name, account)])

    why = talk.converse(opening)

    def ending() -> dict[str, Any]:
        state = tools_actor.load_state(talk.ctx)
        submitted = state.get("submitted")
        bundle = None if not submitted else {"session_dir": submitted["submission"], "label": submitted["label"], "bundle_hash": submitted["bundle_hash"]}
        parent = _version_of(tc, talk.ctx, trial_run)
        told: dict[str, Any] = {"outcome": "submitted" if bundle is not None else "stopped", "bundle": bundle, "handed": name,
                                "code_changed": None, "scope_changed": None, "library_changed": None, "changed": None, "ended_by": why}
        if bundle is not None and parent is not None:
            told.update(_compared(parent, Path(bundle["session_dir"])))
        return told

    return tc.log.once(end, ending, role=ROLE, stage=stage, run=name)


def _accounted(name: str, account: Mapping[str, Any] | None) -> list[str]:
    """The paragraphs of ``account``: the Host's own changes in the runs handed; the version that was not taken and its retests."""
    if account is None or "changed" not in account:
        return []
    changed = [host_changes.sentence(run, change) for run, change in account["changed"].items()]
    refused, told = account.get("refused"), []
    if refused:
        told = [texts.NOT_TAKEN.format(stage=refused["stage"], made="" if refused["of_it"] else texts.MADE_THE_RUN.format(run=name))]
        told += [texts.RAN_FROM.format(n=refused["n"])]
        told += [said.format(starts=", ".join(refused["starts"][kind])) for kind, said in texts.RAN_FROM_EACH.items() if refused["starts"].get(kind)]
        told += [texts.FILES_ARE_ITS_NO_LOSS if refused.get("rule") == "no_loss" else texts.FILES_ARE_ITS]
    return [paragraph for paragraph in ("\n".join(changed), " ".join(told)) if paragraph]


# ------------------------------------------------------------------------------------------------ the dossier
def dossier(tc: Any, stage: str, *, ctx: Any = None, tools: ToolSet | None = None) -> str:
    """``case.md`` of a fresh start of the Actor's conversation in ``stage`` (design §4); the digests of the runs it holds
    are :func:`held_digests`."""
    ctx = ctx if ctx is not None else _context(tc, stage, {})
    state = tools_actor.load_state(ctx)
    campaign = tc.campaign
    turns_left = max(0, campaign.turns_allowed(ROLE) - tc.turns_used(ROLE))
    lines = [f"# Task {tc.index} of {len(campaign.tasks)}: \"{tc.instruction}\"", "", f"Stage: {stage}. Your turns left in this task: {turns_left}.", ""]
    given, room = tools_actor.allowance(ctx, state), tools_actor.left(ctx, state)
    lines += ["## Budgets left in this stage", "",
              f"- practice runs: {room['practice_runs']} of {given['practice_runs']}",
              f"- control steps: {room['control_steps']} of {given['control_steps']}",
              f"- {'verdict runs' if stage == STAGE else 'submissions'}: {room['verdict_runs']} of {given['verdict_runs']}"]
    observations = _observations_left(tc, ctx, stage, state)
    if observations is not None:
        lines.append(f"- observation queries: {observations[0]} of {observations[1]}")
    lines.append("")
    rows = [(item.get("stage"), verdict) for item in state.get("earlier") or () for verdict in item.get("verdicts") or ()]
    rows += [(state.get("stage"), verdict) for verdict in state.get("verdicts") or ()]
    if rows:
        lines += ["## Verdict runs", "", "| # | stage | run | completed | principle 1 | principle 2 | what followed | your expectation held |",
                  "|---|---|---|---|---|---|---|---|"]
        for number, (where, verdict) in enumerate(rows, 1):
            words = verdict.get("principles") or {}
            lines.append(f"| {number} | {where} | {verdict.get('run')} | {verdict.get('completed')} | {words.get('principle_1')} | {words.get('principle_2')} | "
                         f"{verdict.get('judgement')} | {verdict.get('prediction_held')} |")
        lines.append("")
    versions = [event for event in tc.log.read() if event.get("kind") == "actor_submission"]
    if versions:
        lines += ["## Versions you submitted, in order", ""]
        root = _run_root(ctx)
        before = None
        for event in versions:
            change = event.get("change") if isinstance(event.get("change"), Mapping) else {}
            lines.append(f"- {event.get('stage')} #{event.get('n')}: {event.get('label')} ({str(event.get('bundle_hash'))[:12]})"
                         + (f"; what failed: {_short(change.get('failed'))}; what you changed: {_short(change.get('change'))}" if change else ""))
            now = None if root is None or not event.get("label") else root / "host_only" / "dev" / str(event["label"])
            if before is not None and now is not None:
                try:
                    lines.append(f"  - changed since the version before: {json.dumps(tools_actor.changed_between(before, now), sort_keys=True)}")
                except (OSError, ValueError):
                    pass
            before = now
        lines.append("")
    out = Path(ctx.work) / OUT
    lines += [f"## Your files now (/work/{OUT})", ""]
    for file in (*submissions.HANDS_OVER,):
        path = out / file
        lines.append(f"- {file}: " + (f"{path.stat().st_size} bytes, sha256 {hashlib.sha256(path.read_bytes()).hexdigest()[:12]}" if path.is_file() else "none"))
    lines.append("")
    notes = Path(ctx.work) / "notes.md"
    if notes.is_file():
        text = notes.read_text(encoding="utf-8", errors="replace")
        lines += ["## Your notes (/work/notes.md)", "", text[:NOTES_CHARS] + (f"\n[cut at {NOTES_CHARS} characters: the file holds the rest]" if len(text) > NOTES_CHARS else ""), ""]
    held = list(state.get("runs") or {})
    lines += ["## Runs you hold", "", ("One digest each is in `runs/` beside this file: " + ", ".join(held)) if held else "None yet.", ""]
    if tools is None:
        tools = _toolset(ctx, _observation_allowance(campaign, stage, state))
    lines += ["## The task text you were started with", "", tools_actor.start_text(ctx, tools)[1].rstrip(), ""]
    return "\n".join(lines)


def held_digests(ctx: Any) -> dict[str, Any]:
    """The public digest of every run the Actor holds (what ``run_view`` gives), by name; a run without a record is left out."""
    from friday_one.episodes import Run, Start, public_digest

    found: dict[str, Any] = {}
    for name, held in (tools_actor.load_state(ctx).get("runs") or {}).items():
        start = held.get("start") or {}
        try:
            run = Run(name=name, directory=Path(held["directory"]), host_dir=Path("/nonexistent"), purpose=str(held.get("kind")),
                      start=Start(task=str(start.get("task")), seed=int(start.get("seed") or 0)), valid=True, summary=None)
            found[name] = public_digest(run)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return found


# ------------------------------------------------------------------------------------------------ one conversation
class _Conversation:
    """The Actor's conversation in one stage: its context, its tools turn by turn, its messages, its loop."""

    def __init__(self, tc: Any, stage: str, extra: Mapping[str, Any]) -> None:
        self.tc, self.stage = tc, stage
        self.ctx = _context(tc, stage, extra)
        self.base = int(tc.log.once(f"{stage}:observations-before", lambda: {"spent": _observations_spent(tc)}, role=ROLE, stage=stage)["spent"])
        self.permit()

    def permit(self) -> None:
        """Every run the Actor holds may be seen again (a frame store is new in a new process; the look is the context's)."""
        frames = getattr(self.ctx, "frames", None)
        if frames is None:
            return
        for name, held in (tools_actor.load_state(self.ctx).get("runs") or {}).items():
            try:
                frames.permit(types.SimpleNamespace(name=name, directory=Path(held["directory"])))
            except (ValueError, OSError, KeyError):
                pass  # a run without a public record has no frames to see

    def tools(self) -> ToolSet:
        # Read at every query, as the practice runs and control steps are: a verdict that leads to a revision adds its queries at once.
        return _toolset(self.ctx, lambda: self.base + _observation_allowance(self.tc.campaign, self.stage, tools_actor.load_state(self.ctx)))

    def converse(self, opening: Callable[[Any, ToolSet], str]) -> str:
        """Turns until the stage ended (``closed``), the Actor's turns or tokens are used (``turns_used``), or it made no
        progress in the registered number of turns in a row (``no_progress``, :meth:`friday_one.task.TaskContext.no_progress`)."""
        tc, stage = self.tc, self.stage
        why: list[str] = []

        def ended() -> bool:
            self.wait()
            if tools_actor.closed(tools_actor.settle_lost(self.ctx)) is not None:
                why.append("closed")
            elif _used_up(tc, stage):
                why.append("turns_used")
            elif tc.no_progress(ROLE, stage):  # ended as for turns used, with its own reason (session.turns_without_progress)
                why.append("no_progress")
            return bool(why)

        while tc.turn_unfinished(ROLE, stage) or not ended():  # a turn that was killed is taken again before anything is read
            n = _turn_number(tc, stage)
            tools = self.tools()
            message = self.message(n, tools, opening)
            if tc.turn_unfinished(ROLE, stage):
                message = self.restarted(n) + message
            system = tools_actor.start_text(self.ctx, tools)[0]
            try:
                tc.turn(ROLE, stage, message, tools, system_prompt=system, case=dossier(tc, stage, ctx=self.ctx, tools=tools), runs=held_digests(self.ctx))
            except TurnsUsed:
                return "turns_used"
        return why[-1]

    def wait(self) -> None:
        """Wait for the Actor's runs still in flight after its turn (their results are the next message); a stop is read."""
        while tools_actor.join_running(self.ctx, WAIT_SLICE_S):
            if self.tc.stop_requested():
                raise TaskStop("a stop was asked for while a run of the Actor was in flight", hold=True)

    def restarted(self, n: int) -> str:
        """What turn ``n``, taken again after a kill, is told before its message: the results of its runs that the Host
        completed while the kill kept them from the ticket's thread (``tools_actor._settle``), a call of theirs the kill cut
        told as completed. Chosen once per attempt as a step of the log; the tickets are marked given."""
        ctx = self.ctx
        tools_actor.settle_lost(ctx)
        sid = f"turn:{ROLE}:{self.stage}:{n}"
        key = f"{self.stage}:restart:{n}:{getattr(self.tc.log.state().steps.get(sid), 'attempts', 0)}"

        def recovered() -> list[dict[str, Any]]:
            return [ticket for ticket in tools_actor.finished(ctx) if ticket.get("recovered")]

        if self.tc.log.state().steps.get(key) is None and not recovered():
            return ""

        def choose() -> dict[str, Any]:
            cut = list(self.tc.cut_calls(ROLE, self.stage)) if hasattr(self.tc, "cut_calls") else []
            chosen = []
            for ticket in recovered():
                call = next((item for item in cut if item["tool"] == ticket.get("kind")), None)
                if call is not None:
                    cut.remove(call)
                chosen.append({"id": ticket["id"], "withheld": bool(ctx.scan(tools_actor.cut(str(ticket.get("text", ""))))),
                               "call": None if call is None else {"tool": call["tool"], "seq": call["seq"]}})
            return {"tickets": chosen}

        told = self.tc.log.once(key, choose, role=ROLE, stage=self.stage, n=n)
        ids = [item["id"] for item in told.get("tickets") or ()]
        tools_actor.mark_delivered(ctx, ids)
        texts, parts = tools_actor.ticket_texts(ctx, ids), []
        for item in told.get("tickets") or ():
            ticket = texts.get(item["id"]) or {}
            head = COMPLETED.format(tool=item["call"]["tool"], n=item["call"]["seq"]) if item.get("call") else ""
            parts.append(head + (tools_actor.WITHHELD if item["withheld"] else tools_actor.cut(f"Ticket {item['id']} ({ticket.get('kind')}):\n{ticket.get('text', '')}")))
        return "".join(part + "\n\n" for part in parts)

    def message(self, n: int, tools: ToolSet, opening: Callable[[Any, ToolSet], str]) -> str:
        """The message of turn ``n``: chosen once as a step of the log (which tickets, or what is left), told the same way again."""
        ctx = self.ctx

        def choose() -> dict[str, Any]:
            if n == 1:
                return {"kind": "opening", "tickets": []}
            found = tools_actor.finished(ctx)
            if found:
                return {"kind": "results", "tickets": [{"id": ticket["id"], "withheld": bool(ctx.scan(tools_actor.cut(str(ticket.get("text", "")))))} for ticket in found]}
            return {"kind": "left", "tickets": [], "left": tools_actor.left(ctx, tools_actor.load_state(ctx))}

        told = self.tc.log.once(f"{self.stage}:message:{n}", choose, role=ROLE, stage=self.stage, n=n)
        ids = [item["id"] for item in told.get("tickets") or ()]
        tools_actor.mark_delivered(ctx, ids)
        if told["kind"] == "opening":
            return opening(ctx, tools)
        if told["kind"] == "results":
            texts = tools_actor.ticket_texts(ctx, ids)
            parts = []
            for item in told["tickets"]:
                ticket = texts.get(item["id"]) or {}
                parts.append(tools_actor.WITHHELD if item["withheld"] else tools_actor.cut(f"Ticket {item['id']} ({ticket.get('kind')}):\n{ticket.get('text', '')}"))
            return RESULTS + "\n\n".join(parts)
        room = told["left"]
        return LEFT.format(practice_runs=room["practice_runs"], control_steps=room["control_steps"], verdict_runs=room["verdict_runs"],
                           verdicts="verdict runs" if self.stage == STAGE else "submissions")


# ------------------------------------------------------------------------------------------------ helpers
def _context(tc: Any, stage: str, extra: Mapping[str, Any]) -> Any:
    ctx = tc.context(ROLE, stage, out=OUT, principles_version=PRINCIPLES_VERSION, **dict(extra))
    (Path(ctx.work) / OUT).mkdir(parents=True, exist_ok=True)
    if "package" not in ctx.extra:
        ctx.extra["package"] = _package(ctx)
    return ctx


def _toolset(ctx: Any, observations: int | Callable[[], int]) -> ToolSet:
    from friday_one.curation.view import LibraryView, register_library_tools

    tools = ToolSet([Budget(tools_perception.OBSERVATION_BUDGET, observations)])
    tools_actor.register(tools, ctx)
    tools_perception.register(tools, ctx, names=(*tools_perception.TOOL_NAMES, tools_perception.PROBE))
    if isinstance(getattr(ctx, "library", None), LibraryView):
        register_library_tools(tools, ctx)
    return tools


def _done(tc: Any, sid: str) -> dict[str, Any] | None:
    step = tc.log.state().steps.get(sid)
    return dict(step.outputs or {}) if step is not None and step.state == "done" else None


def _turn_number(tc: Any, stage: str) -> int:
    """The turn ``tc.turn`` takes next in ``stage``: the first unfinished one, else the next number (its own rule)."""
    prefix = f"turn:{ROLE}:{stage}:"
    numbers = {int(sid[len(prefix):]): step.state for sid, step in tc.log.state().steps.items() if sid.startswith(prefix) and sid[len(prefix):].isdigit()}
    unfinished = sorted(number for number, state in numbers.items() if state != "done")
    return unfinished[0] if unfinished else len(numbers) + 1


def _used_up(tc: Any, stage: str) -> bool:
    """Whether the next turn would be refused for the role's turns or the stage's tokens (so that no message is chosen for it)."""
    if tc.turns_used(ROLE) >= tc.campaign.turns_allowed(ROLE):
        return True
    try:
        return tc.campaign.stage_tokens(ROLE, stage) - tc.stage_tokens_used(ROLE, stage) <= 0
    except (AttributeError, KeyError, TypeError):
        return False


def _observation_allowance(campaign: Any, stage: str, state: Mapping[str, Any]) -> int:
    told = campaign.develop_allowance(tools_actor.revisions_of(state)) if stage == STAGE else campaign.challenge_allowance()
    return int(told["observation_queries"])


def _observations_spent(tc: Any) -> int:
    """Observation queries the conversation spent before this stage (its accounts carry over from turn to turn)."""
    accounts = tc.conversation(ROLE).accounts() or {}
    told = (accounts.get("budgets") or {}).get(tools_perception.OBSERVATION_BUDGET) or {}
    return int(told.get("spent") or 0)


def _observations_left(tc: Any, ctx: Any, stage: str, state: Mapping[str, Any]) -> tuple[int, int] | None:
    before = _done(tc, f"{stage}:observations-before")
    if before is None:
        return None
    given = _observation_allowance(tc.campaign, stage, state)
    spent = _observations_spent(tc) - int(before.get("spent") or 0)
    return max(0, given - spent), given


def _run_root(ctx: Any) -> Path | None:
    root = getattr(ctx.episodes, "run_root", None)
    return None if root is None else Path(root)


def _inner(episodes: Any) -> Any:
    """The episodes behind the machine's guard (``HostEpisodes.inner``), or the episodes themselves."""
    return getattr(episodes, "inner", episodes)


def _freezer(tc: Any, hasher: Callable[[Any], str] | None) -> tools_actor.Freezer:
    """The freeze of a submission with the seed plan its formal run is planned with (the runner's campaign file)."""
    inner = _inner(tc.episodes)
    runner = getattr(inner, "runner", None)
    mapping = getattr(runner, "campaign", None)
    if not isinstance(mapping, Mapping):
        file = getattr(runner, "campaign_file", None)
        if file is None:
            raise ValueError("the episodes name no campaign file of their runner: a submission could not be frozen as its formal run is planned")
        from friday_agent.campaign import load_campaign

        mapping = load_campaign(Path(file))
    # The runner's own bundle hash when it has one (the stand-in runner's, on CPU); the Host's simulator otherwise.
    return tools_actor.freezer_of(inner.run_root, mapping, inner.plan_of_task(tc.task), hasher=hasher or getattr(runner, "hasher", None),
                                  motion_checks=getattr(runner, "motion_checks", None))


def _package(ctx: Any) -> dict[str, Any] | None:
    """The registered package of the library the Actor reads (``handover.json["package"]``: its label and the digest of its
    manifest), or None when the task reads no library or its version is no package registered in the run root."""
    record = getattr(getattr(ctx, "library", None), "record", None) or {}
    label, root = record.get("label"), _run_root(ctx)
    if not label or root is None:
        return None
    from friday_agent import development
    from friday_agent.rehearsal import Places
    from friday_one.curation.ports import package_label

    try:
        label = package_label(ctx.campaign, str(label))  # the store's L<n> is handed as the package <tag>-l<n>
    except ValueError:
        pass

    try:
        _directory, _package_files, digest = development._handed_package(Places(root=root, config=root / "config-not-used"), str(label))
    except (ValueError, OSError):
        return None
    return {"label": str(label), "manifest_sha256": digest}


def _frozen_bundle(state: Mapping[str, Any]) -> dict[str, Any] | None:
    verdict = next((item for item in reversed(state.get("verdicts") or ()) if item.get("judgement") == "frozen"), None)
    if verdict is None:
        return None
    record = next((item for item in reversed(state.get("submissions") or ()) if item.get("label") == verdict.get("label")), None)
    if record is None:
        return None
    return {"session_dir": record["submission"], "label": record["label"], "bundle_hash": record.get("bundle_hash"), "run": verdict.get("run")}


def _verdicts(state: Mapping[str, Any]) -> list[dict[str, Any]]:
    keys = ("n", "run", "label", "valid", "completed", "principles", "judgement", "prediction_held", "differs_in")
    return [{key: verdict.get(key) for key in keys} for verdict in state.get("verdicts") or ()]


def _short(text: Any, limit: int = 300) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[:limit] + " [...]"


def _get(thing: Any, name: str, default: Any = None) -> Any:
    return thing.get(name, default) if isinstance(thing, Mapping) else getattr(thing, name, default)


def _handed(trial_run: Any) -> tuple[str, Path, dict[str, Any]]:
    start = _get(trial_run, "start")
    scene = _get(start, "scene")
    told = {"task": str(_get(start, "task")), "seed": int(_get(start, "seed")), "scene": None if scene is None else [str(part) for part in scene]}
    return str(_get(trial_run, "name")), Path(str(_get(trial_run, "directory"))), told


def _hand(ctx: Any, name: str, directory: Path, start: Mapping[str, Any], *, ran: Path | None = None, valid: Any = None) -> dict[str, Any]:
    tools_actor.hand_run(ctx, name, directory, start, ran=ran, valid=valid if type(valid) is bool else None)
    return {"run": name, "start": dict(start)}


def _words(verdict: Any) -> dict[str, Any]:
    principles = _get(verdict, "principles") or {}
    completed = _get(verdict, "completed")
    return {"completed": "unknown" if completed is None else ("yes" if completed else "no"),
            "principle_1": principles.get("principle_1", "undetermined"), "principle_2": principles.get("principle_2", "undetermined")}


def _version_of(tc: Any, ctx: Any, trial_run: Any) -> Path | None:
    """The session of the version ``trial_run`` ran: its bundle hash (the run's summary) among the Actor's submissions."""
    summary = _get(trial_run, "summary")
    if not isinstance(summary, Mapping):
        host = _get(trial_run, "host_dir")
        try:
            summary = json.loads((Path(str(host)) / "summary.json").read_text(encoding="utf-8")) if host else None
        except (OSError, ValueError):
            summary = None
    ran = summary.get("bundle_hash") if isinstance(summary, Mapping) else None
    root = _run_root(ctx)
    if not ran or root is None:
        return None
    label = next((event.get("label") for event in reversed(tc.log.read()) if event.get("kind") == "actor_submission" and event.get("bundle_hash") == ran), None)
    directory = None if label is None else root / "host_only" / "dev" / str(label)
    return directory if directory is not None and directory.is_dir() else None


def _claims(model: Any) -> dict[tuple[str, str, str], Any]:
    found: dict[tuple[str, str, str], Any] = {}
    for skill in (model.get("skills") or ()) if isinstance(model, Mapping) else ():
        if not isinstance(skill, Mapping) or not isinstance(skill.get("name"), str):
            continue
        for kind in ("conditions", "effects"):
            for item in skill.get(kind) or ():
                if isinstance(item, Mapping) and isinstance(item.get("name"), str):
                    found[(skill["name"], kind, item["name"])] = item.get("scope")
    return found


def _compared(before: Path, after: Path) -> dict[str, Any]:
    """What changed from the version ``before`` to ``after``: the Actor's own program text, a claim's scope, and the skills."""
    try:
        old_program = (before / "actor_out" / submissions.PROGRAM).read_text(encoding="utf-8")
        new_program = (after / "actor_out" / submissions.PROGRAM).read_text(encoding="utf-8")
        old_model = json.loads((before / "actor_out" / submissions.MODEL).read_text(encoding="utf-8"))
        new_model = json.loads((after / "actor_out" / submissions.MODEL).read_text(encoding="utf-8"))
        changed = tools_actor.changed_between(before, after)
    except (OSError, ValueError):
        return {}
    old_claims, new_claims = _claims(old_model), _claims(new_model)
    scope = any(old_claims[key] != new_claims[key] for key in set(old_claims) & set(new_claims))
    return {"code_changed": old_program != new_program, "scope_changed": scope, "library_changed": _taken_otherwise(old_model, new_model), "changed": changed}


def _taken_otherwise(before: Any, after: Any) -> dict[str, list[str]] | None:
    """What two declarations take otherwise from the library: the skills taken, dropped and ``wired`` otherwise (another fact under a
    port, another value of a parameter); None when nothing. Such a change is in no line of the Actor's own program."""
    def taken(model: Any) -> dict[str, dict[str, Any]]:
        listed = (model.get("skills") or ()) if isinstance(model, Mapping) else ()
        return {str(skill[SHARED]): {key: skill.get(key) or {} for key in REFERENCE_KEYS} for skill in listed if isinstance(skill, Mapping) and skill.get(SHARED)}

    old, new = taken(before), taken(after)
    told = {"taken": sorted(set(new) - set(old)), "dropped": sorted(set(old) - set(new)), "wired": sorted(name for name in set(old) & set(new) if old[name] != new[name])}
    return {key: names for key, names in told.items() if names} or None
