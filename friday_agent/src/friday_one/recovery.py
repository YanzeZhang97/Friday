"""What a stop of the Host leaves of a task's turns, put into the task's log; and what the operator's word ends.

The rules, whatever moment a stop falls on (``tests/unit/test_one_recovery.py``, the interrupted walks of
``test_one_walk.py``):

* **Every attempt of a turn is accounted for once.** A turn's step has one outcome for each attempt: ``step_done`` (the
  turn ended; its outputs hold its tokens), ``turn_held`` (the Host ended it at the usage line), ``turn_charged`` (a stop
  or a failure cut it: what the ledger charged for it, counted to the stage it was of) or ``turn_refused`` (no client was
  started for it: nothing was used, and it is not one of the role's turns). :func:`settle_turns` writes what is missing
  from the conversation's own rows (``conversation.json``: ``step``, ``step_attempt``), which hold the ledger's charge;
  called again it writes nothing. So the tokens of a stage add up to what the ledger charged for its turns.
* **A turn that ended is not taken again.** When the client had ended the turn and only the log's line was missing, the
  turn is adopted from its row (:func:`adopt_turn`), as an episode with a complete record is.
* **The operator's word ends what waited for it.** A refusal that "the operator reads why" halts the campaign and is over
  with the ``halt_cleared`` of that halt; the count that led to it begins again there (:func:`acknowledged_at`). A restart
  alone ends nothing.
* **What was cut while it was written is never taken for whole and never in the way.** A library version, a package or a
  frozen record is written in place, the file that makes it one last. One without that file is moved aside at the next start,
  before its step is done again, and the campaign's log says so (:func:`put_aside_cut`).
* **No state of the ledgers traps the campaign.** What an interruption can leave there is mended at the next start when the
  records say how (``sessions.recover``), else ``run`` names it and the operator's ``clear`` mends it on record
  (:func:`mend_ledgers`), without dropping a charge and without giving an opportunity.

Rows and events of framework_one 1.0 have no ``step``: nothing is derived from them and they count as 1.0 counted them.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

TURN_CHARGED = "turn_charged"
TURN_REFUSED = "turn_refused"
LEDGER_MENDED = "ledger_mended"
CUT_WRITE = "cut_write_put_aside"
PROCESS = uuid.uuid4().hex[:12]  # this process of the Host
TWO_INVALID = "two formal runs in a row were not valid"  # in the halt's reason, which ``clear`` copies


def events_of(log: Any, kind: str) -> list[dict[str, Any]]:
    return [event for event in log.read() if event.get("kind") == kind]


# --------------------------------------------------------------------------------------------- turns
def _rows(conversation: Any) -> list[dict[str, Any]]:
    """The turns of a conversation as it recorded them; [] for a stand-in that keeps none."""
    state_file = getattr(conversation, "state_file", None)
    return list(conversation.state()["turns"]) if isinstance(state_file, Path) and state_file.is_file() else []


def _in_progress(conversation: Any) -> bool:
    state_file = getattr(conversation, "state_file", None)
    return isinstance(state_file, Path) and state_file.is_file() and conversation.state().get("in_progress") is not None


def _row_of(rows: list[dict[str, Any]], sid: str, attempt: int) -> dict[str, Any] | None:
    return next((row for row in reversed(rows) if row.get("step") == sid and row.get("step_attempt") == attempt), None)


def settle_turns(tc: Any) -> int:
    """Write what each attempt of the task's turns used that ended without its step's ``step_done``; how many were written.
    The turns of a conversation in progress are left out: they are closed first (``machine.close_turn``)."""
    steps = {sid: step for sid, step in tc.log.state().steps.items() if step.kind == "turn"}
    events = tc.log.read()
    told = {(event.get("step"), event.get("attempt")) for event in events if event.get("kind") in ("turn_held", TURN_CHARGED, TURN_REFUSED)}
    begun = {(event.get("step"), event.get("attempt")): bool(event.get("rows")) for event in events if event.get("kind") == "turn_calls_from"}
    written = 0
    for role in sorted({str(step.inputs.get("role")) for step in steps.values()}):
        conversation = tc.conversation(role)
        if _in_progress(conversation) or not isinstance(getattr(conversation, "tools_record", None), Path):
            continue
        rows = _rows(conversation)
        for sid, step in steps.items():
            if step.inputs.get("role") != role:
                continue
            for attempt in range(1, step.attempts + 1):
                # An attempt stopped before ``turn_calls_from`` never came to a client; one of a turn that keeps no rows says nothing.
                if (sid, attempt) in told or not begun.get((sid, attempt), True) or (step.state == "done" and attempt == step.attempts):
                    continue
                same = {"step": sid, "role": role, "stage": step.inputs.get("stage"), "attempt": attempt}
                row = _row_of(rows, sid, attempt)
                if row is None:
                    tc.log.append(TURN_REFUSED, **same, reason=step.error if attempt == step.attempts else None)
                elif row.get("ended") == "usage_hold":  # stopped between the row of a held turn and the log's line of it
                    tc.log.append("turn_held", **same, reason=str(row.get("usage_hold") or "the usage line"), budget_tokens=row.get("budget_tokens"),
                                  session_id=row.get("session_id"))
                else:
                    tc.log.append(TURN_CHARGED, **same, ended=row.get("ended"), budget_tokens=row.get("budget_tokens"), full_tokens=row.get("full_tokens"),
                                  usage=(row.get("outputs") or {}).get("usage"), ledger_sessions=row.get("ledger_sessions"), charged_from=row.get("charged_from"))
                written += 1
    return written


def adopt_turn(tc: Any, step: Any) -> bool:
    """Whether a turn a stop left open had been ended by its client, its conversation closed (``machine.close_turn``): its
    step is then done with what the turn's row holds. A turn the usage line held, or whose tools did not connect, is taken
    again by the rules of :meth:`friday_one.task.TaskContext.turn`."""
    from friday_one import task

    role = str((step.inputs or {}).get("role"))
    conversation = tc.conversation(role)
    row = _row_of(_rows(conversation), step.id, step.attempts)
    if row is None or not row.get("complete") or row.get("ended") == "usage_hold" or (row.get("outputs") or {}).get("tools_connected") is False:
        return False
    begun = next((int(event["offset"]) for event in tc.log.read() if event.get("kind") == task.TURN_CALLS_FROM and event.get("step") == step.id), 0)
    calls = task.calls_of_turn(getattr(conversation, "tools_record", None), begun, _ReadOnly(row.get("read_only_tools") or ()))
    outputs = {"stage": step.inputs.get("stage"), **row["outputs"], "calls": calls}
    tc.log.append("step_done", step=step.id, step_kind="turn", attempt=step.attempts, outputs=outputs, recovery="adopted")
    return True


class _ReadOnly:
    """The tools of a turn as its record names them: enough for :func:`friday_one.task.calls_of_turn`."""

    def __init__(self, read_only: Any) -> None:
        self._read_only = frozenset(read_only)

    def tool(self, name: str) -> Any:
        return type("Told", (), {"annotations": {"readOnlyHint": name in self._read_only}})()


def seal_hit(log: Any, text: str, **told: Any) -> None:
    """Record that the seal withheld ``text``. A result bound for a turn's message is scanned before the turn, and again when
    the message is made again: by a restarted Host, or for a turn that was held, cut or failed. That is the same result
    (``again``), not a second one for the ceiling. Every other scan counts, a tool's asked again in one turn too."""
    sha256 = hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()
    state, events = log.state(), log.read()
    in_a_turn = any(state.steps[sid].kind == "turn" for sid in state.open)
    before = [event for event in events if event.get("kind") == "seal_hit" and event.get("text_sha256") == sha256 and event.get("in_a_turn") is False
              and event.get("role") == told.get("role")]
    again = not in_a_turn and bool(before) and (before[-1].get("process") != PROCESS or any(
        event["seq"] > before[-1]["seq"] and event.get("kind") in ("turn_held", "step_interrupted", "step_failed") for event in events))
    log.append("seal_hit", **told, text_sha256=sha256, in_a_turn=in_a_turn, process=PROCESS, **({"again": True} if again else {}))


# --------------------------------------------------------------------------------------------- the operator's word
def acknowledged_at(tc: Any, words: str) -> float | None:
    """When the operator last cleared a halt whose reason holds ``words``; None when none was."""
    log = tc.campaign_log or tc.log
    times = [float(event.get("time") or 0.0) for event in log.read() if event.get("kind") == "halt_cleared" and words in str(event.get("why") or "")]
    return max(times) if times else None


def two_invalid_in_a_row(tc: Any, prefix: str) -> bool:
    """Whether the last two formal runs of ``prefix`` (a role's in one stage) were not valid, of those made since the operator
    last read why; the campaign is then halted for the operator, whichever role asked. An invalid run is no verdict and is
    charged to no one, so that the runs after the operator's word are none beyond those registered."""
    where = f"task {getattr(tc, 'index', None)}, {prefix.rstrip(':')}"
    read, state = acknowledged_at(tc, where), tc.log.state()
    runs = [state.steps[sid] for sid, outputs in state.done_with(prefix) if outputs.get("formal")]
    runs = [step for step in runs if read is None or float(step.done_at or 0.0) > read]
    if len(runs) < 2 or any((step.outputs or {}).get("valid") for step in runs[-2:]):
        return False
    log = tc.campaign_log or tc.log
    if log.state().halted is None:
        log.append("halted", why=f"{TWO_INVALID} ({where}: {', '.join(step.id for step in runs[-2:])}); the operator reads why, and `clear` lets the next one be made")
    return True


# ------------------------------------------------------------------------------------ what a stop cut in the writing
def _whole(record: Path) -> bool:
    try:
        return isinstance(json.loads(record.read_text(encoding="utf-8")), dict)
    except (OSError, ValueError):
        return False


def put_aside_cut(campaign: Any, log: Any) -> list[dict[str, Any]]:
    """Move aside what a stop cut while the framework wrote it into its place, and say so on the campaign's log: a library
    version ``L<n>`` without its ``release.json``, a package without its ``registration.json``, a program's frozen record that
    ends in the middle (a file that was begun counts as missing). Each is refused as written already when its step is done
    again, so that in 1.0 no start came past it until a hand removed it. A library version and its package whose step ended are
    left where they are whatever they lack: that is damage, and their readers say so. Of a gate's package and of a frozen record
    it is not asked which step they belong to: what is not whole is moved whenever it was written. Kept in
    ``run-root/host_only/cut``, which nothing reads. Called at each start of the machine, under the campaign's lock, before any
    step is taken again, and by ``init``, which takes no lock, before the empty library is made."""
    from friday_one.events import EventLog
    from friday_one.task import task_dir

    host = Path(campaign.run_root) / "host_only"
    library, dev = host / "library", host / "dev"

    def ended(name: str) -> bool:
        """Whether the step that writes the library version ``L<n>`` or its package ``<tag>-l<n>`` is done."""
        number = re.fullmatch(rf"(?:L|{re.escape(str(campaign.tag).rstrip('-'))}-+l)(\d+)", name)
        if number is None:  # a package of the Curator's gate, named by its content: made again from it
            return False
        n = int(number.group(1))
        return log.state().is_done("C:L0") if n == 0 else EventLog(task_dir(campaign, n) / "events.jsonl").state().is_done("curate:release")

    written = [(path, path / "release.json") for path in sorted(library.glob("L*")) if path.is_dir()]
    written += [(path, path / "registration.json") for path in sorted((dev / "packages").glob("*")) if path.is_dir()]
    written += [(path, path) for path in sorted(dev.glob("frozen*.json"))]
    told = []
    for path, record in written:
        if _whole(record) or ended(path.name):
            continue
        aside = host / "cut"
        aside.mkdir(parents=True, exist_ok=True, mode=0o700)
        to = aside / f"{len(list(aside.iterdir())) + 1:03d}-{path.name}"
        files = sum(1 for item in path.rglob("*") if item.is_file()) if path.is_dir() else 1
        path.rename(to)
        told.append(log.append(CUT_WRITE, what=str(path.relative_to(host)), lacks=record.name, files=files, kept_as=str(to.relative_to(host))))
    return told


# --------------------------------------------------------------------------------------------- the ledgers
def torn_line(path: Path) -> bytes:
    """What stands after the last newline of a ledger: a line whose write was cut (power, a full disk); b"" when none."""
    data = Path(path).read_bytes() if Path(path).is_file() else b""
    return data[data.rfind(b"\n") + 1:]


def _ledger_path(campaign: Any, name: str) -> Path:
    return Path(campaign.dir) / f"{name}-ledger.jsonl"


def _noted_sessions(campaign: Any) -> tuple[set[str], bool]:
    """The ledger sessions the campaign's conversations have in progress, and whether one has begun a session it had not
    yet noted the id of (``sessions.recover`` finds that one)."""
    noted, unnamed = set(), False
    for path in sorted(Path(campaign.dir).glob("tasks/T*/*/conversation.json")):
        begun = (json.loads(path.read_text(encoding="utf-8")) or {}).get("in_progress")
        if begun:
            noted.add(str(begun.get("ledger_session")))
            unnamed = unnamed or begun.get("ledger_session") is None
    return noted, unnamed


def torn_refusals(campaign: Any, names: Iterable[str]) -> list[str]:
    return [f"the last line of {_ledger_path(campaign, name).name} is cut ({len(torn)} bytes): nothing can be read or charged until the operator sets it aside "
            f"(`python -m friday_one clear {campaign.dir} --by NAME --note TEXT`, which shows and keeps it)"
            for name in names if (torn := torn_line(_ledger_path(campaign, name)))]


def session_refusals(campaign: Any, ledger: Any) -> list[str]:
    """What an interruption left on the sessions' ledger that refuses every later session and that no start mends by itself."""
    noted, unnamed = _noted_sessions(campaign)
    found = []
    for reason in getattr(ledger, "blocked", ()):
        kind, _, rest = str(reason).partition(":")
        if kind in ("stopped", "usage_not_counted") or (kind == "session_not_ended" and rest not in noted and not unnamed):
            found.append(f"the sessions ledger says {reason}: `python -m friday_one clear {campaign.dir} --by NAME --note TEXT` closes it on record, after reading why")
    return found


def reopen_after_reset(campaign: Any, ledger: Any, log: Any, *, now: float) -> bool:
    """A ledger the provider's limit stopped goes on once the window that refused has reset, as a turn held at the usage line
    does: the newest reading on file must hold no turn now and must have held one when it was read. Any other stop, and a
    limit no reading shows, waits for the operator."""
    from friday_one import usage

    stops = [str(reason) for reason in getattr(ledger, "blocked", ()) if str(reason).startswith("stopped:")]
    if not stops or not all(reason.startswith("stopped:limit_reached:") for reason in stops):
        return False
    reading = usage.newest(campaign)
    if not reading or usage.hold_reason(campaign, reading) is None or usage.hold_reason(campaign, reading, now=now) is not None:
        return False
    note = f"the window that refused has reset ({usage.hold_reason(campaign, reading)})"
    ledger.resume(by="friday_one", note=note)
    log.append(LEDGER_MENDED, ledger="sessions", did="resumed", reasons=stops, by="friday_one", note=note)
    return True


def mend_ledgers(campaign: Any, log: Any, names: Iterable[str], open_ledgers: Callable[[Any], Mapping[str, Any]], *, by: str, note: str) -> list[dict[str, Any]]:
    """The operator's ``clear`` for the ledgers; the events written, one for each thing done; [] when nothing was to do. The
    caller holds the campaign's lock: no machine runs.

    * A cut last line is kept beside the ledger (``<ledger>.cut-<n>``) and in the event, and taken off it; a whole entry that
      only lacked its newline is given it. The entry was never read by anyone: a session whose end was cut is open again and
      is closed and charged from its stream at the next start.
    * A session whose usage is not counted is settled with what its kept transcript and stream show
      (:func:`friday_one.sessions.usage_on_record`), named as a floor; nothing that is on record is left out.
    * A session no conversation names never had a client (the conversation notes it before one is started): closed, nothing used.
    * A stop of the ledger (the provider's limit, a login, another model) goes on by the operator's word."""
    done = []
    for name in names:
        path = _ledger_path(campaign, name)
        torn = torn_line(path)
        if not torn:
            continue
        try:
            whole = isinstance(json.loads(torn), dict)
        except ValueError:
            whole = False
        if whole:
            with open(path, "ab") as stream:
                stream.write(b"\n")
        else:
            n = 1 + len(list(path.parent.glob(f"{path.name}.cut-*")))
            path.with_name(f"{path.name}.cut-{n}").write_bytes(torn)
            with open(path, "rb+") as stream:
                stream.truncate(path.stat().st_size - len(torn))
        done.append(log.append(LEDGER_MENDED, ledger=name, did="newline_added" if whole else "cut_line_set_aside", line=torn.decode("utf-8", errors="replace"), by=by, note=note))
    from friday_one import sessions

    ledger = open_ledgers(campaign).get("sessions")
    if ledger is None:
        return done  # an evaluation of given programs has no sessions
    noted, unnamed = _noted_sessions(campaign)
    for reason in [str(item) for item in ledger.blocked]:
        kind, _, rest = reason.partition(":")
        if kind == "usage_not_counted":
            usage, source = sessions.usage_on_record(next(entry for entry in reversed(ledger.entries) if entry["entry"] == "session_end" and entry["session"] == rest))
            ledger.settle(rest, by=by, note=f"{note} [{source}]", usage=usage)
            done.append(log.append(LEDGER_MENDED, ledger="sessions", did="settled", session=rest, usage=usage, charged_from=source, by=by, note=note))
        elif kind == "session_not_ended" and rest not in noted and not unnamed:
            ledger.end_session(rest, status="failed_to_start", usage=dict.fromkeys(sessions.FIELDS, 0), reconciled=False, raw={"closed_by": by, "note": note, "no_client_was_started": True})
            done.append(log.append(LEDGER_MENDED, ledger="sessions", did="closed", session=rest, by=by, note=note))
    stops = [str(reason) for reason in ledger.blocked if str(reason).startswith("stopped:")]
    if stops:
        ledger.resume(by=by, note=note)
        done.append(log.append(LEDGER_MENDED, ledger="sessions", did="resumed", reasons=stops, by=by, note=note))
    return done
