"""Friday 1.0: a role's conversation on one task, run one turn at a time (design §4, B §2.3-§2.6).

One :class:`Conversation` per role per task, never across tasks. A turn is one client process (``claude --print``),
started by :func:`run_turn` in the role sandbox of :mod:`friday_agent.roles`, with the Host's tools served for the
turn's time by :mod:`friday_one.toolserver` and reached through :mod:`friday_one.relay`. The first turn starts the
client's session (``--session-id``); a later one continues it (``--resume``) or starts afresh from the Host's dossier,
by a fixed rule no model decides (:func:`resume_or_fresh`).

Each conversation has a directory of its own::

    <dir>/conversation.json   what the turns left: the client's session, its transcript, the last request, the turns
    <dir>/config/             the client's configuration directory: ``login-directory`` and ``projects/`` only, so
                              that no other conversation or campaign sees this one's transcript
    <dir>/host/               the Host's: the record of every turn (``turns/NNN/``), the copy of the transcript
    <dir>/tools.jsonl         the tool server's record of every call of every turn (a call's ``gpu_wait_s`` is read here)
    <dir>/quota.json          what the tools have used, after the last turn (:meth:`ToolSet.accounts`)
    <dir>/channel/            the directory of the tool server's socket (elsewhere when that path would be too long)
    <dir>/work/               the workspace, unless the caller names another

The transcript stays in ``projects/<folder>/`` between turns, where the client wrote it; after every turn a copy is
taken to the Host with the folder it was found in, its size and digest. A turn that resumes uses it in place when it
is still the one recorded, puts the Host's copy back into the same folder when it is gone (``-work``, the folder of the
working directory, when no folder was recorded), and starts afresh when neither can be had. A client that refuses to
resume is followed, in the same turn, by a fresh start when the caller gave a dossier.

Accounting: each client process is one session of the ledger it is given (the campaign's sessions ledger), charged
its budget tokens -- input, cache creation and output -- as :mod:`friday_agent.roles` charges a session; a turn is one
process, two when a refused resume is followed by a fresh start. The model and effort are the campaign's, and are
checked against the stream and the transcript as the launcher checks them. A process is charged its own usage, every
request of it on every model (:func:`usage_reading`): the increment of the result's ``modelUsage`` over what it carried
in, since client 2.1.341 carries ``modelUsage`` on over ``--resume`` (restored from the last ``cost-state`` row of the
transcript) while its result's ``usage`` is the process's own main loop and leaves out, for one, the automatic
compaction of the context. :func:`recount` reads the charges of a ledger written before this again.

Wall clock: the role's ``turn_wall_clock_s`` counts the turn's own time. Seconds a tool call spent waiting at the GPU
gate are left out and recorded as external, as the call's record line gives them (``gpu_wait_s``, which the tool
writes through :meth:`CallContext.note`); at most the wall clock itself is left out, and a turn is not cut while a tool
call is in flight unless the call outlives the inline wait by a minute.

The usage line (design §10, :mod:`friday_one.usage`): every ``rate_limit_event`` of the stream is written, as it comes,
to the campaign's ``usage/``. A reading at or over the campaign's lines, ``rejected``, or saying that paid extra usage is
drawn on ends the client at once, as a stop does, and the turn ends ``usage_hold`` (interrupted, with the reason in
``TurnResult.usage_hold``); its process is charged what it used -- the client writes the event with its first request,
so a turn started over a line costs at most that request -- and the ledger records it as ``stopped_before_allowance``
(``extra_usage`` for paid extra usage, which stops the ledger as the launcher's own check does). A held turn is not
counted among the role's turns, and the conversation goes on from it when the turn is taken again. Under the campaign's
``usage.at_seven_day_line: finish_turn`` a session that runs is not ended by the line of a longer window alone: the turn
ends by itself and is a turn like any other, its record says that the reading came (``usage_line.went_on_past_the_line``),
and the guard before the next turn holds.

Not verified with the real client (no live session was run): that ``--resume`` finds the transcript in the folder of
the working directory and keeps the session's id, what the result's usage counts after a resume, how the cache is read
on a warm resume, and how the client treats a tool call of several minutes. ``deploy/checks/one_probe.py`` asks each.
"""

from __future__ import annotations

import contextlib
import dataclasses
import fcntl
import hashlib
import json
import math
import os
import re
import shutil
import signal
import subprocess
import threading
import time
import uuid
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from friday_agent import roles
from friday_agent.ledger import LedgerRefusal, UsageIncomplete, UsageLedger, budget_tokens, full_usage_tokens, normal_usage, usage_of_models
from friday_one import usage as usage_line
from friday_one.toolserver import SOCKET_NAME, SOCKET_PATH_BYTES, Broker, ToolSet

RELAY = Path(__file__).resolve().with_name("relay.py")
SERVER = "host"  # the model sees the Host's tools as mcp__host__<tool>
CHANNEL_FILES_IN_SANDBOX = "/opt/friday"  # a tmpfs of its own, made read-only once the relay and the configuration are bound in it
RELAY_IN_SANDBOX = f"{CHANNEL_FILES_IN_SANDBOX}/relay.py"
MCP_CONFIG_IN_SANDBOX = f"{CHANNEL_FILES_IN_SANDBOX}/mcp-config.json"
CHANNEL_IN_SANDBOX = "/run/friday"  # read-only: a socket is connected to through a read-only bind, not written
ENVIRONMENT_ALLOWED = ("MAX_MCP_OUTPUT_TOKENS", "MCP_TIMEOUT", "MCP_TOOL_TIMEOUT")  # counts the client reads; nothing else of the Host's
_ENVIRONMENT_VALUE = re.compile(r"^[1-9][0-9]{0,9}$")
DEFAULT_FOLDER = "-work"  # the client's folder below projects/ for the working directory /work
STATE_FILE = "conversation.json"
STARTS = ("first", "resume", "fresh")
DEFER_AFTER_INLINE_WAIT_S = 60.0
USAGE_TOLERANCE = 0.02  # two readings of a usage agree when they differ by at most this share


class TurnRefused(roles.RoleRefused):
    """No client was started for the turn; ``reasons`` say why. Nothing was charged."""


# ------------------------------------------------------------------------------ the rule
def resume_or_fresh(*, last_request_at: float | None, context_tokens: int | None, now: float, idle_below_s: float, context_at_most: int) -> tuple[str, str]:
    """``("resume" | "fresh", why)`` for a conversation that has a session: design §4, a fixed rule.

    Resume when the last request is under ``idle_below_s`` old (the cache is still warm) or the conversation holds at
    most ``context_at_most`` tokens (a cold resume repays no more than a dossier would); otherwise start afresh from
    the dossier. What is not known (no request on record, no count) does not argue for a resume.
    """
    if last_request_at is not None and now - last_request_at < idle_below_s:
        return "resume", "the_last_request_is_recent"
    if context_tokens is not None and context_tokens <= context_at_most:
        return "resume", "the_conversation_is_small"
    return "fresh", "the_conversation_is_large_and_idle" if context_tokens is not None else "the_conversation_is_idle_and_its_size_unknown"


def rule_of(campaign: Any) -> dict[str, float]:
    """The thresholds of the rule, as the campaign registers them (``session``)."""
    return {"idle_below_s": float(campaign.session["resume_if_idle_below_s"]), "context_at_most": int(campaign.session["resume_if_context_at_most"])}


def next_start(conversation: Conversation, campaign: Any, now: float) -> tuple[str, str]:
    """How the next turn of ``conversation`` starts: ``first`` when it has no session yet, else by :func:`resume_or_fresh`."""
    state = conversation.state()
    if state["session_id"] is None:
        return "first", "no_session_yet"
    if state.get("resume_refused_for") == state["session_id"]:
        return "fresh", "the_client_refused_to_resume_the_session"
    return resume_or_fresh(last_request_at=state["last_request_at"], context_tokens=state["context_tokens"], now=now, **rule_of(campaign))


# ------------------------------------------------------------------------------ the conversation
class Conversation:
    """One role's conversation on one task, in a directory of its own (see the module's documentation)."""

    def __init__(self, role: str, task: str, dir: Path | str, *, workspace: Path | str | None = None, channel_root: Path | str | None = None) -> None:
        if not isinstance(role, str) or not role or not isinstance(task, str) or not task:
            raise ValueError("a conversation is of a role and a task, each named")
        self.role = role
        self.task = task
        self.dir = Path(dir)
        if not self.dir.is_absolute():
            raise ValueError("the directory of a conversation is named by an absolute path")
        self.workspace = self.dir / "work" if workspace is None else Path(workspace)
        self.channel_root = Path("/tmp") if channel_root is None else Path(channel_root)

    config_dir = property(lambda self: self.dir / "config")
    host_dir = property(lambda self: self.dir / "host")
    tools_record = property(lambda self: self.dir / "tools.jsonl")
    quota_file = property(lambda self: self.dir / "quota.json")
    state_file = property(lambda self: self.dir / STATE_FILE)

    @property
    def channel_dir(self) -> Path:
        """The directory of the tool server's socket: ``<dir>/channel`` when the socket's path fits a unix socket, else
        a directory of this conversation's own below ``channel_root``, named by a digest of the conversation's path."""
        own = self.dir / "channel"
        if len(os.fsencode(own / SOCKET_NAME)) <= SOCKET_PATH_BYTES:
            return own
        return self.channel_root / ("friday-one-" + hashlib.sha256(os.fsencode(self.dir.resolve())).hexdigest()[:20])

    def state(self) -> dict[str, Any]:
        """What the turns so far left (``conversation.json``); a conversation without one has had no turn."""
        if self.state_file.is_file():
            return json.loads(self.state_file.read_text(encoding="utf-8"))
        return {"role": self.role, "task": self.task, "session_id": None, "session_ids": [], "transcript": None, "last_request_at": None,
                "context_tokens": None, "prompt_tokens_by_session": {}, "turns": [], "in_progress": None}

    def _save(self, state: Mapping[str, Any]) -> None:
        temporary = self.state_file.with_name(f".{STATE_FILE}.{os.getpid()}.tmp")
        temporary.write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8")
        os.chmod(temporary, 0o600)
        os.replace(temporary, self.state_file)

    def save_accounts(self, accounts: Mapping[str, Any]) -> None:
        """Write ``quota.json`` whole or not at all. It is written before the note of the turn in progress is taken away:
        between the two the record of the calls and this file say the same, and after them only this file is read."""
        temporary = self.quota_file.with_name(f".{self.quota_file.name}.{os.getpid()}.tmp")
        temporary.write_text(json.dumps(accounts, indent=1) + "\n", encoding="utf-8")
        os.replace(temporary, self.quota_file)

    def accounts(self) -> dict[str, Any] | None:
        """What the tools had used after the last turn, to go on from (:meth:`ToolSet.load_accounts`); None before any.

        After a turn the Host did not see to its end, the state after the last call on record is newer than
        ``quota.json``: it is read from the tool server's record (budgets, and the quota of each tool called). A call
        whose answer never left the Host has no such state and is not counted, as an interrupted run is not charged."""
        kept = json.loads(self.quota_file.read_text(encoding="utf-8")) if self.quota_file.is_file() else None
        state = self.state()
        if state["in_progress"] is None or not self.tools_record.is_file():
            return kept
        accounts = {"budgets": dict((kept or {}).get("budgets", {})), "quotas": dict((kept or {}).get("quotas", {}))}
        for row in _rows(self.tools_record, state["in_progress"].get("tools_record_from", 0)):
            after = row.get("state_after") if row.get("op") in ("call", "call_charged") else None
            if isinstance(after, Mapping):
                accounts["budgets"].update(after.get("budgets") or {})
                if isinstance(after.get("quota"), Mapping) and isinstance(row.get("tool"), str):
                    accounts["quotas"][row["tool"]] = after["quota"]
        return accounts

    def open(self, login: Path | None) -> None:
        """Make the directories, and name the login the client uses (``login-directory``) when there is one."""
        for directory in (self.dir, self.config_dir, self.config_dir / "projects", self.host_dir):
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.workspace.mkdir(parents=True, exist_ok=True)
        named = self.config_dir / roles.LOGIN_DIRECTORY_FILE
        if login is not None:
            if named.is_file() and named.read_text(encoding="utf-8").strip() != str(login):
                raise TurnRefused(("the_conversation_names_another_login",))
            if not named.exists():
                named.write_text(f"{login}\n", encoding="utf-8")
                os.chmod(named, 0o600)
        elif named.exists():
            raise TurnRefused(("the_conversation_names_a_login_the_campaign_does_not",))
        if self.state_file.is_file() and self.state()["role"] != self.role:
            raise TurnRefused(("the_directory_is_a_conversation_of_another_role",))

    @contextlib.contextmanager
    def _turn_lock(self):
        descriptor = os.open(self.dir / ".turn.lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise TurnRefused(("a_turn_of_the_conversation_is_running",)) from None
            yield
        finally:
            os.close(descriptor)


# ------------------------------------------------------------------------------ the result of a turn
@dataclasses.dataclass(frozen=True)
class TurnResult:
    """How a turn ended. ``ended`` is the status of its last process, as the ledger has it (``ok``, ``error``,
    ``timeout``, ``stopped_before_allowance`` when it reached the role's turn tokens, ...); ``usage`` and
    ``budget_tokens`` are of all its processes; ``context_tokens`` and ``last_request_at`` (``time.time()``) of its
    last request, None when it made none; ``session_id`` the client's session the conversation goes on with;
    ``interrupted`` when the client did not end the turn itself (killed, timed out, died, or no result line)."""

    ended: str
    usage: dict[str, int] | None
    context_tokens: int | None
    last_request_at: float | None
    session_id: str
    interrupted: bool
    turn: int
    start: str
    start_reason: str
    budget_tokens: int | None
    ledger_sessions: tuple[str, ...]
    text: str | None
    tools_connected: bool | None  # the Host's server was reported connected; None: the turn had no tools
    wall_s: float
    external_s: float  # of wall_s, seconds the tool calls waited at the GPU gate
    record: Path
    usage_hold: str | None = None  # why the usage line ended the turn (``ended == "usage_hold"``)
    compactions: tuple[Mapping[str, Any], ...] = ()  # of the context, by the client, in the turn (:func:`compaction_of`)
    response_limit_hits: int = 0  # responses cut at the client's limit of one response: what they had thought did not reach the next request


# ------------------------------------------------------------------------------ the channel in the sandbox
def mcp_configuration(server: str = SERVER) -> dict[str, Any]:
    """The client's MCP configuration: one stdio server, the relay, as the sandbox holds it."""
    return {"mcpServers": {server: {"type": "stdio", "command": "/usr/bin/python3", "args": ["-I", RELAY_IN_SANDBOX, f"{CHANNEL_IN_SANDBOX}/{SOCKET_NAME}"]}}}


def channel_binds(*, relay: Path, mcp_config: Path, channel_dir: Path) -> list[str]:
    """The bubblewrap options that put the relay, the configuration and the socket's directory in the sandbox, read-only."""
    return [
        "--tmpfs", CHANNEL_FILES_IN_SANDBOX,
        "--ro-bind", str(relay), RELAY_IN_SANDBOX,
        "--ro-bind", str(mcp_config), MCP_CONFIG_IN_SANDBOX,
        "--remount-ro", CHANNEL_FILES_IN_SANDBOX,
        "--ro-bind", str(channel_dir), CHANNEL_IN_SANDBOX,
    ]


LOGIN_KEPT = (".credentials.json", ".claude.json", "projects", "settings.json")  # what a session's client needs of a login directory
# The client's own stamps, its account's policy files, and the files of a rehearsal's stand-in client (a login directory holds none).
LOGIN_KEPT_PREFIXES = (".last-", "policy-limits.json", "remote-settings.json", "standin-")


def login_masks(login_dir: Path | None, empty_file: Path) -> list[str]:
    """The bubblewrap options that hide what else lies in the login directory from a session's client.

    The sandbox binds the whole login directory as the client's configuration directory (the client rewrites its login
    there) and the conversation's own ``projects/`` over the one there. A login directory that an operator also works
    from holds more: histories of prompts and of edited files, plugins, skills, snapshots. None of it is for a role's
    session, and none of it may be written by one: every directory of it but ``projects`` gets an empty one of the
    sandbox's own in its place, every file but the login's own (:data:`LOGIN_KEPT`, :data:`LOGIN_KEPT_PREFIXES`) an
    empty file. A link is left as it is (what it names is not in the sandbox unless it lies in the directory). What is
    made in the directory after this list was taken is not hidden: the list is taken anew for every turn."""
    if login_dir is None:
        return []
    options: list[str] = []
    for entry in sorted(Path(login_dir).iterdir()):
        if entry.name in LOGIN_KEPT or entry.name.startswith(LOGIN_KEPT_PREFIXES) or entry.is_symlink():
            continue
        target = f"{roles.CONFIG}/{entry.name}"
        if entry.is_dir():
            options += ["--tmpfs", target]
        elif entry.is_file():
            options += ["--bind", str(empty_file), target]
    return options


def client_command(base: list[str], *, server: str | None, resume: bool) -> list[str]:
    """The launcher's client command for a turn: with tools, the MCP configuration and the permission for that server's
    tools (``--strict-mcp-config`` stays: no other server); when resuming, ``--resume`` in place of ``--session-id``."""
    argv = list(base)
    if server is not None:
        at = argv.index("--strict-mcp-config") + 1
        argv[at:at] = ["--mcp-config", MCP_CONFIG_IN_SANDBOX, "--allowedTools", f"mcp__{server}__*"]
    if resume:
        argv[argv.index("--session-id")] = "--resume"
    return argv


def allowed_environment(given: Mapping[str, str] | Iterable[tuple[str, str]] | None) -> list[tuple[str, str]]:
    """Variables for a turn's environment, of :data:`ENVIRONMENT_ALLOWED` only, as digits; ValueError for anything else."""
    pairs = () if given is None else (given.items() if isinstance(given, Mapping) else given)
    kept: dict[str, str] = {}
    for name, value in pairs:
        if name not in ENVIRONMENT_ALLOWED:
            raise ValueError(f"{name!r} is not a variable a turn can be given; only {', '.join(ENVIRONMENT_ALLOWED)}")
        if not isinstance(value, str) or not _ENVIRONMENT_VALUE.match(value):
            raise ValueError(f"{name} is given as a whole number above zero, in digits")
        kept[name] = value
    return sorted(kept.items())


def channel_refusals(channel_dir: Path, *, workspace: Path, home: roles.RoleHome) -> tuple[str, ...]:
    """Why a channel's directory cannot be bound into the sandbox: it must hold the tool server's socket and nothing
    else, and lie neither in nor around the workspace, the configuration or login directory, the repository or the
    Host's directory of the conversation."""
    if channel_dir.is_symlink() or not channel_dir.is_dir():
        return ("tool_channel_is_not_a_directory",)
    held = sorted(os.listdir(channel_dir))
    reasons = []
    if SOCKET_NAME not in held:
        reasons.append("tool_channel_has_no_server")
    if any(name != SOCKET_NAME for name in held):
        reasons.append("tool_channel_holds_more_than_its_socket")
    place = channel_dir.resolve()
    for name, other in (("workspace", workspace), ("configuration_directory", home.config_dir), ("host_directory", home.host_dir),
                        *(() if home.login_dir is None else (("login_directory", home.login_dir),)), ("repository", Path(__file__).resolve().parents[3])):
        other = Path(other).resolve()
        if place == other or place in other.parents or other in place.parents:
            reasons.append(f"tool_channel_overlaps_the_{name}")
    return tuple(reasons)


# ------------------------------------------------------------------------------ what a turn reads
def compaction_of(event: Mapping[str, Any]) -> dict[str, Any]:
    """One compaction of the context by the client, from its line ``compact_boundary``: ``at`` (the time the client wrote it),
    ``trigger`` (``auto`` when the context was full), ``tokens_before`` and ``tokens_after`` of the context, and the ``seconds`` it
    took. What the client did not tell is None. Read from the stream, or from a transcript (which spells the fields otherwise)."""
    told = next((event[key] for key in ("compact_metadata", "compactMetadata") if isinstance(event.get(key), Mapping)), {})

    def number(*names: str) -> int | float | None:
        return next((told[name] for name in names if type(told.get(name)) in (int, float)), None)

    took = number("duration_ms", "durationMs")
    return {"at": event.get("written_at") or event.get("timestamp"), "trigger": told.get("trigger"), "tokens_before": number("pre_tokens", "preTokens"),
            "tokens_after": number("post_tokens", "postTokens"), "seconds": None if took is None else took / 1000.0}


class _TurnStream(roles.SessionStream):
    """The launcher's reading of the stream, and what the rule needs of it: the size of the context and when the last request was."""

    def __init__(self, clock: Callable[[], float] = time.time, on_rate_limit: Callable[[dict[str, Any]], None] | None = None) -> None:
        super().__init__()
        self._clock = clock
        self._on_rate_limit = on_rate_limit
        self.context_tokens: int | None = None
        self.last_request_at: float | None = None
        self.rate_limit_events = 0
        self.compactions: list[dict[str, Any]] = []
        self._compacted: set[str] = set()

    def feed(self, line: str) -> None:
        super().feed(line)
        try:
            event = json.loads(line)
        except ValueError:
            return
        if isinstance(event, dict) and event.get("type") == "system" and event.get("subtype") == "compact_boundary":
            compaction, name = compaction_of(event), event.get("uuid")
            if name is None or name not in self._compacted:  # one line of the client is one compaction, however often it is shown
                self._compacted.add(str(name))
                self.compactions.append(compaction)
        if isinstance(event, dict) and isinstance(event.get("rate_limit_info"), dict):
            self.rate_limit_events += 1
            if self._on_rate_limit is not None:
                self._on_rate_limit(event)  # in the thread that reads the stream: before the next line is read
        if isinstance(event, dict) and event.get("type") == "assistant" and isinstance(event.get("message"), dict):
            self.last_request_at = self._clock()
            try:
                usage = normal_usage(event["message"].get("usage"))
            except UsageIncomplete:
                return
            self.context_tokens = usage["input_tokens"] + usage["cache_creation_input_tokens"] + usage["cache_read_input_tokens"]


def _rows(path: Path, offset: int = 0) -> list[dict[str, Any]]:
    """The complete JSON lines of a record from ``offset`` on; a line not yet written whole is left for later."""
    if not path.is_file():
        return []
    with open(path, "rb") as stream:
        stream.seek(offset)
        data = stream.read()
    rows = []
    for line in data.split(b"\n")[:-1]:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


class _GpuWaits:
    """The seconds the tool calls of a turn waited at the GPU gate, as their lines in the tool server's record give them."""

    def __init__(self, record: Path) -> None:
        self.record = record
        self.start = record.stat().st_size if record.is_file() else 0
        self._lock = threading.Lock()

    @classmethod
    def of(cls, record: Path, start: int) -> float:
        """The seconds the calls recorded from byte ``start`` on waited at the gate (a turn read after the Host stopped)."""
        waits = cls(record)
        waits.start = int(start)
        return waits.seconds()[0]

    def seconds(self) -> tuple[float, int]:
        """The sum of ``gpu_wait_s`` over the lines written since the turn began, and how many lines named one."""
        with self._lock:
            total, rows = 0.0, 0
            for row in _rows(self.record, self.start):
                wait = row.get("gpu_wait_s")
                if type(wait) in (int, float) and math.isfinite(wait) and wait >= 0:
                    total, rows = total + float(wait), rows + 1
            return total, rows


def _start_of(pid: int) -> str | None:
    """When a process began, in the kernel's count: with its number it names one process and no later one."""
    try:
        return Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace").rsplit(")", 1)[1].split()[19]
    except (OSError, IndexError):
        return None


def _stop_client(process: subprocess.Popen) -> None:
    """Ends a turn's client with everything of its sandbox, however soon after its start.

    Bubblewrap ties what it starts to its own life (``--die-with-parent``) only once the sandbox stands, some milliseconds
    after the start. Killed alone before that it leaves its child behind: waiting for ever, or going on to start the client
    for nobody. So the turn's process group ends with it (``start_new_session`` gave the turn one of its own), and so does the
    child it had by then, which leaves that group while the sandbox is made."""
    if process.poll() is not None:
        return
    begun: dict[int, str | None] = {}
    with contextlib.suppress(OSError):
        begun = {int(pid): _start_of(int(pid)) for pid in Path(f"/proc/{process.pid}/task/{process.pid}/children").read_text().split()}
    with contextlib.suppress(OSError):
        os.killpg(process.pid, signal.SIGKILL)
    for pid, start in begun.items():
        if start is not None and _start_of(pid) == start:
            with contextlib.suppress(OSError):
                os.kill(pid, signal.SIGKILL)


class _Watch(threading.Thread):
    """Stops the client when the turn's own time, the wall clock less the GPU waits, is used up."""

    def __init__(self, process: subprocess.Popen, *, wall_clock_s: float, waits: _GpuWaits, broker: Broker | None, defer_s: float) -> None:
        super().__init__(name="friday-one-turn-watch", daemon=True)
        self.process, self.wall_clock_s, self.waits, self.broker, self.defer_s = process, wall_clock_s, waits, broker, defer_s
        self.started = time.monotonic()
        self.fired = False
        self.done = threading.Event()

    def excluded(self, elapsed: float) -> float:
        return min(self.waits.seconds()[0], self.wall_clock_s, elapsed)

    def run(self) -> None:
        while not self.done.wait(0.25):
            elapsed = time.monotonic() - self.started
            over = elapsed - self.excluded(elapsed) - self.wall_clock_s
            if over <= 0:
                continue
            if self.broker is not None and self.broker.unfinished and over <= self.defer_s:
                continue  # a call in flight is let end: its record says how long it waited at the gate
            self.fired = True
            _stop_client(self.process)
            return


FIELDS = ("input_tokens", "cache_creation_input_tokens", "output_tokens", "cache_read_input_tokens")
COST_STATE = "cost-state"  # the client's transcript row of what its session has used; client 2.1.341 writes one as a process ends


def _prompt(usage: Mapping[str, int] | None) -> int | None:
    return None if usage is None else usage["input_tokens"] + usage["cache_creation_input_tokens"] + usage["cache_read_input_tokens"]


def per_model(model_usage: Any) -> dict[str, dict[str, int]] | None:
    """A ``modelUsage`` (the result's, or a ``cost-state`` row's) in the four API fields, model by model; None when incomplete."""
    if not isinstance(model_usage, Mapping) or not model_usage:
        return None
    try:
        return {str(model): usage_of_models({model: record}) for model, record in model_usage.items()}
    except UsageIncomplete:
        return None


def _total(models: Mapping[str, Mapping[str, int]]) -> dict[str, int]:
    return {name: sum(int(usage[name]) for usage in models.values()) for name in FIELDS}


def _minus(after: Mapping[str, Mapping[str, int]], before: Mapping[str, Mapping[str, int]]) -> dict[str, dict[str, int]]:
    """Model by model and field by field; a model only ``before`` has gives negative figures (no increment can be read)."""
    return {model: {name: int((after.get(model) or {}).get(name, 0)) - int((before.get(model) or {}).get(name, 0)) for name in FIELDS}
            for model in sorted(set(after) | set(before))}


def _plus(models: Mapping[str, Mapping[str, int]], usage: Mapping[str, int], model: str) -> dict[str, dict[str, int]]:
    told = {name: {field: int(value) for field, value in values.items()} for name, values in models.items()}
    row = told.setdefault(model, dict.fromkeys(FIELDS, 0))
    for name in FIELDS:
        row[name] += int(usage.get(name) or 0)
    return told


def _corrected(after: Mapping[str, Mapping[str, int]], before: Mapping[str, Mapping[str, int]], own: Mapping[str, int] | None,
               main: str | None) -> tuple[dict[str, dict[str, int]], list[str]]:
    """The increment of counters that did not all run on, never negative, and what was found (:func:`usage_reading`)."""
    told, found = {}, []
    for model, increment in _minus(after, before).items():
        if min(increment.values()) >= 0:
            told[model] = dict(increment)
        elif model not in after:  # a model of an earlier process this figure leaves out: nothing of it is this process's
            told[model] = dict.fromkeys(FIELDS, 0)
            found.append(f"a_model_is_gone:{model}")
        elif sum(increment.values()) < 0:
            told[model] = {name: int(after[model][name]) for name in FIELDS}
            found.append(f"a_model_began_again:{model}")
        else:
            told[model] = {name: max(0, value) for name, value in increment.items()}
            found.append(f"a_field_went_back:{model}")
    if own is not None and main in told and any(told[main][name] < int(own[name]) for name in FIELDS):
        told[main] = {name: max(told[main][name], int(own[name])) for name in FIELDS}
        found.append(f"less_than_the_process_showed:{main}")
    return told, found


def usage_reading(result: Mapping[str, Any] | None, stream_usage: Mapping[str, int] | None, earlier_prompt_tokens: int,
                  carried: Iterable[tuple[str, Mapping[str, Mapping[str, int]]]] | None = None, model: str | None = None) -> dict[str, Any]:
    """What the client says one process used, read against what the stream showed of it, and what the process is charged.

    ``reads_as`` is of the result's ``usage``, compared on the prompt side (input + cache creation + cache read), which
    the stream carries whole: ``per_process`` when it is the stream's, ``cumulative`` when it is the stream's plus the
    earlier processes of the session, ``first_process`` when there were none (the two cannot be told apart), else
    ``unknown``. Client 2.1.341 reads ``per_process``.

    The charge (``charge``) is the process's own usage, every request of it on every model: the increment of the
    result's ``modelUsage`` over what the process carried in (``carried``: candidates in order, per model, see
    :func:`_carried_in`; None for a session's first process). ``modelUsage`` holds requests that neither the result's
    ``usage`` nor the stream shows, such as the client's automatic compaction of the context (kept as
    ``beyond_result_usage``), and client 2.1.341 carries it on over ``--resume`` (each process's figure holds the
    earlier processes' again). How it reads is told from the numbers each turn, never from the client's version
    (``model_usage_reads_as``): an increment over a carried-in candidate that is nowhere negative and holds at least the
    process's own requests (the result's usage when that is one process's, else the stream's, on the prompt side)
    reads ``cumulative``, the first such candidate being taken; else ``modelUsage`` itself, when it holds them and lies
    nearer to them than to them with what was carried in, reads ``per_process``; with nothing carried in,
    ``first_process``. Otherwise it is ``unknown``: charged the largest of the candidates (the result's own usage, each
    corrected increment, the stream's), not reconciled. No ``modelUsage``
    (``absent``): the result's usage when it is one process's, else the stream's (not reconciled); a process cut before
    its result is charged its stream's usage, as the launcher charges one.

    The corrected increment (:func:`_corrected`) is for counters that did not run on: a model whose count went down as a
    whole began again and is charged as it stands, a single field that went back is charged nothing below zero, and the
    process's own requests are charged at the least. So no charge is negative and none is below what the process itself
    showed; and ``modelUsage`` as it stands is charged to a resumed process only when it exceeds the process's own requests
    by less than half of what was carried in, so that the earlier processes are never charged whole a second time.
    ``anomalies`` names what was found; a charge of a corrected increment is not reconciled."""
    reported = models = of_models = None
    if result is not None:
        with contextlib.suppress(UsageIncomplete):
            reported = normal_usage(result.get("usage"))
        models = per_model(result.get("modelUsage"))
        of_models = None if models is None else _total(models)
    told, seen = _prompt(reported or of_models), _prompt(stream_usage)

    def near(a: int, b: int) -> bool:
        return abs(a - b) <= USAGE_TOLERANCE * max(a, b, 1)

    if told is None or seen is None:
        reads_as = "unknown"
    elif earlier_prompt_tokens == 0 and near(told, seen):
        reads_as = "first_process"
    elif near(told, seen):
        reads_as = "per_process"
    elif earlier_prompt_tokens and near(told, seen + earlier_prompt_tokens):
        reads_as = "cumulative"
    else:
        reads_as = "unknown"
    own = reported if reported is not None and reads_as in ("first_process", "per_process") else None
    floor = (1 - USAGE_TOLERANCE) * (_prompt(own if own is not None else stream_usage) or 0)
    candidates = [(str(name), {key: dict(value) for key, value in before.items()}) for name, before in (carried or ())]
    checked: dict[str, str] = {}
    anomalies: list[str] = []
    floor_usage = own if own is not None else stream_usage

    def full(usage: Mapping[str, int] | None) -> int:
        return 0 if usage is None else full_usage_tokens({name: int(usage[name]) for name in FIELDS})

    def one_process_alone(before: Mapping[str, Mapping[str, int]]) -> bool:
        """Whether ``modelUsage`` as it stands is nearer to this process's requests than to them and what was carried in."""
        return abs(full(of_models) - full(floor_usage)) < abs(full(of_models) - full(floor_usage) - full(_total(before)))

    def verdict(models_used: Mapping[str, Mapping[str, int]]) -> str:
        if any(value < 0 for usage in models_used.values() for value in usage.values()):
            return "negative"
        return "fits" if (_prompt(_total(models_used)) or 0) >= floor else "short_of_the_process_own_requests"

    def charge(source: str, by_model: Mapping[str, Mapping[str, int]] | None, usage: Mapping[str, int] | None, reads: str, reconciled: bool,
               carried_from: str | None = None) -> dict[str, Any]:
        counted = None if usage is None else {name: int(usage[name]) for name in FIELDS}
        beyond = None
        if counted is not None and own is not None and source.startswith("model_usage"):
            beyond = {name: counted[name] - own[name] for name in FIELDS}
        return {"result_usage": reported, "result_usage_of_models": of_models, "stream_usage": dict(stream_usage) if stream_usage else None,
                "earlier_prompt_tokens": earlier_prompt_tokens, "reads_as": reads_as, "model_usage": models, "model_usage_reads_as": reads,
                "carried_in": {"from": carried_from, "candidates": dict(candidates), "checked": checked} if candidates else None,
                "beyond_result_usage": beyond, "anomalies": list(anomalies),
                "charge": {"from": source, "usage": counted, "by_model": None if by_model is None else {key: dict(value) for key, value in by_model.items()},
                           "budget_tokens": None if counted is None else budget_tokens(counted),
                           "full_usage_tokens": None if counted is None else full_usage_tokens(counted), "reconciled": reconciled and counted is not None}}

    if models is None or of_models is None:
        if own is not None:
            return charge("result_usage", None, own, "absent", True)
        return charge("stream_usage", None, stream_usage, "absent", False)
    if not candidates:
        if verdict(models) == "fits":
            return charge("model_usage", models, of_models, "first_process", True)
    else:
        for name, before in candidates:
            increment = _minus(models, before)
            checked[name] = verdict(increment)
            if checked[name] == "fits":
                reads = "cumulative" if any(_total(before).values()) else "first_process"
                return charge("model_usage_increment", increment, _total(increment), reads, True, carried_from=name)
        checked["model_usage_itself"] = verdict(models)
        fullest = max((before for _name, before in candidates), key=lambda before: full(_total(before)))
        if checked["model_usage_itself"] == "fits" and not one_process_alone(fullest):
            checked["model_usage_itself"] = "holds_what_was_carried_in"
        if checked["model_usage_itself"] == "fits":
            anomalies.append("the_counters_did_not_run_on")  # as a client that counts per process does, or one that began again
            return charge("model_usage", models, of_models, "per_process", True)
    choices: list[tuple[str, Mapping[str, Mapping[str, int]] | None, Mapping[str, int]]] = []
    if own is not None:
        choices.append(("result_usage", None, own))
    if not candidates:
        choices.append(("model_usage", models, of_models))
    for name, before in candidates:
        corrected, found = _corrected(models, before, floor_usage, model)
        anomalies.extend(f"{item}:{name}" for item in found)
        total = _total(corrected)
        if floor_usage is not None:
            total = {field: max(total[field], int(floor_usage[field])) for field in FIELDS}
        choices.append((f"model_usage_increment_over_{name}", corrected, total))
    if stream_usage is not None:
        choices.append(("stream_usage", None, stream_usage))
    source, by_model, usage = max(choices, key=lambda choice: (budget_tokens(choice[2]), -choices.index(choice)))
    return charge(source, by_model, usage, "unknown", False)


def client_cost_state(path: Path, upto: int | None = None, session_id: str | None = None) -> dict[str, dict[str, int]] | None:
    """The ``modelUsage`` of the last ``cost-state`` row of a transcript (of the given session; before byte ``upto``), per
    model: what the client restores when it resumes that session. Read from the end, a block at a time; None when none."""
    try:
        handle = open(path, "rb")  # noqa: SIM115 - read from the end, a block at a time
    except OSError:
        return None
    with handle:
        size = os.fstat(handle.fileno()).st_size
        position = size if upto is None else min(int(upto), size)
        tail = b""
        while position > 0:
            step = min(1 << 20, position)
            position -= step
            handle.seek(position)
            lines = (handle.read(step) + tail).split(b"\n")
            tail, whole = (lines[0], lines[1:]) if position > 0 else (b"", lines)
            for line in reversed(whole):
                if COST_STATE.encode() not in line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict) and row.get("type") == COST_STATE and (session_id is None or row.get("sessionId") in (None, session_id)):
                    found = per_model(row.get("modelUsage"))
                    if found is not None:
                        return found
    return None


def _carried_in(state: Mapping[str, Any], before: Mapping[str, Any] | None, model: str) -> list[tuple[str, dict[str, dict[str, int]]]]:
    """What a resumed process may carry in of its session's ``modelUsage``, as candidates in the order they are tried.

    ``client_record``: the last ``cost-state`` the client wrote in the transcript as it stood before the process (what
    it restores; read from the Host's copy). Then from this conversation's record of the session (``model_usage_by_session``,
    what the client reported, not the ledger's charge): ``last_result_and_cut``, the ``modelUsage`` of its last result
    plus the stream usage of the processes cut since (for a client that kept theirs), and ``last_result``; ``cut_only``
    when no process of the session reached its result; ``nothing`` when no figure is on record at all."""
    session_id = state["session_id"]
    candidates: list[tuple[str, dict[str, dict[str, int]]]] = []
    record = None
    if before and before.get("kept") and before.get("session_id") == session_id:
        record = client_cost_state(Path(before["kept"]), int(before.get("bytes") or 0), session_id)
        if record is not None:
            candidates.append(("client_record", record))
    kept = (state.get("model_usage_by_session") or {}).get(session_id) or {}
    last, cut = kept.get("model_usage"), kept.get("cut_since")
    if last:
        if cut and any(cut.values()):
            candidates.append(("last_result_and_cut", _plus(last, cut, kept.get("cut_model") or model)))
        candidates.append(("last_result", {key: dict(value) for key, value in last.items()}))
    elif cut and any(cut.values()):
        candidates.append(("cut_only", {kept.get("cut_model") or model: {name: int(cut.get(name) or 0) for name in FIELDS}}))
    if record is None and not last:
        candidates.append(("nothing", {}))
    return candidates


def _remember(state: dict[str, Any], session_id: str, reading: Mapping[str, Any], usage: Mapping[str, int] | None, model: str) -> None:
    """Keep what the client reported of the session (its result's ``modelUsage``), or add a cut process's stream usage."""
    memory = state.setdefault("model_usage_by_session", {})
    if reading.get("model_usage"):
        memory[session_id] = {"model_usage": reading["model_usage"], "cut_since": None}
    elif usage is not None and any(usage.values()):
        entry = memory.setdefault(session_id, {"model_usage": None, "cut_since": None})
        entry["cut_since"] = {name: int((entry.get("cut_since") or {}).get(name, 0)) + int(usage[name]) for name in FIELDS}
        entry["cut_model"] = model


# ------------------------------------------------------------------------------ the transcript
def _digest(path: Path, size: int | None = None) -> str:
    digest, left = hashlib.sha256(), (path.stat().st_size if size is None else size)
    with open(path, "rb") as stream:
        while left > 0:
            block = stream.read(min(left, 1 << 20))
            if not block:
                break
            digest.update(block)
            left -= len(block)
    return digest.hexdigest()


def _find_transcript(projects: Path, session_id: str) -> Path | None:
    """``projects/<folder>/<id>.jsonl``, in whichever folder the client wrote it; a link is never followed."""
    if not projects.is_dir() or projects.is_symlink():
        return None
    for folder in sorted(projects.iterdir()):
        path = folder / f"{session_id}.jsonl"
        if not folder.is_symlink() and folder.is_dir() and not path.is_symlink() and path.is_file():
            return path
    return None


def _folder_name(value: Any) -> str:
    """A recorded folder, when it is one plain name below ``projects/``; else the folder of the working directory."""
    return value if isinstance(value, str) and value not in ("", ".", "..") and "/" not in value and "\0" not in value else DEFAULT_FOLDER


def _keep_transcript(conversation: Conversation, session_id: str, directory: Path, before: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Copy the session's transcript and the client's folder beside it to the Host; the transcript stays where it is.

    Returned: the folder it was found in, its size and digest, where the copies are, and this process's part (what
    follows the transcript as it was before the turn, when that is still its beginning), kept in the turn's record."""
    found = _find_transcript(conversation.config_dir / "projects", session_id)
    if found is None:
        return None
    kept_dir = conversation.host_dir / "transcripts"
    kept_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    size = found.stat().st_size
    temporary = kept_dir / f".{session_id}.jsonl.tmp"
    shutil.copyfile(found, temporary)
    os.chmod(temporary, 0o600)
    os.replace(temporary, kept_dir / f"{session_id}.jsonl")
    side, side_kept = found.parent / session_id, None
    if side.is_dir() and not side.is_symlink():
        side_kept = kept_dir / session_id
        shutil.rmtree(side_kept, ignore_errors=True)
        shutil.copytree(side, side_kept, symlinks=True)
    part_from = 0
    if before and before.get("session_id") == session_id and size >= before["bytes"] and _digest(found, before["bytes"]) == before["sha256"]:
        part_from = before["bytes"]
    part = directory / "transcript-part.jsonl"
    with open(found, "rb") as source, open(part, "wb") as target:
        source.seek(part_from)
        shutil.copyfileobj(source, target)
    return {"session_id": session_id, "folder": found.parent.name, "bytes": size, "sha256": _digest(found, size), "kept": str(kept_dir / f"{session_id}.jsonl"),
            "side_kept": None if side_kept is None else str(side_kept), "part": str(part), "part_from_byte": part_from}


def _prepare_resume(conversation: Conversation, state: Mapping[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """The transcript of the session to resume where the client looks for it, or why it cannot be (then a fresh start)."""
    session_id, recorded = state["session_id"], state["transcript"]
    if not recorded or recorded.get("session_id") != session_id:
        return None, "no_transcript_on_record"
    folder = conversation.config_dir / "projects" / _folder_name(recorded.get("folder"))
    in_place = folder / f"{session_id}.jsonl"
    if in_place.is_symlink() or folder.is_symlink():
        return None, "the_transcript_is_a_link"
    if in_place.is_file():
        if in_place.stat().st_size == recorded["bytes"] and _digest(in_place) == recorded["sha256"]:
            return {"folder": folder.name, "restored": False}, None
        return None, "the_transcript_changed_between_turns"
    kept = Path(str(recorded.get("kept")))
    if not kept.is_file() or kept.stat().st_size != recorded["bytes"] or _digest(kept) != recorded["sha256"]:
        return None, "no_copy_of_the_transcript_as_recorded"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    shutil.copyfile(kept, in_place)
    os.chmod(in_place, 0o600)
    side = recorded.get("side_kept")
    if side and Path(side).is_dir() and not (folder / session_id).exists():
        shutil.copytree(side, folder / session_id, symlinks=True)
    return {"folder": folder.name, "restored": True}, None


# ------------------------------------------------------------------------------ a turn
def run_turn(
    conversation: Conversation,
    message: str,
    tools: ToolSet | None,
    campaign: Any,
    *,
    ledger: UsageLedger,
    system_prompt: str,
    dossier: str | Callable[[], str] | None = None,
    client: Path | str | None = None,
    phase: str = "development",
    environment: Mapping[str, str] | None = None,
    relay: Path = RELAY,
    clock: Callable[[], float] = time.time,
    stage: str | None = None,
    step: str | None = None,
    step_attempt: int | None = None,
) -> TurnResult:
    """Run the conversation's next turn: ``message`` is what the Host says now.

    ``tools``: the turn's Host tools (served for the turn's time), or None for file tools only -- the fallback when
    MCP cannot be used. ``campaign``: a :class:`friday_one.config.Campaign` (``model``, ``effort``, ``session``,
    ``budgets``, ``inline_wait_s``, ``login_config``, ``turns_allowed`` are read). ``dossier``: the Host's dossier,
    sent when the turn starts afresh, followed by ``message``; a fresh start without one is refused. ``client``: the
    client's binary (default: ``claude`` on the path). ``stage``: the stage the turn is of, ``step`` and
    ``step_attempt`` the step of the task's log and its attempt, all written on the turn's row (and on a row
    :func:`recover` writes for it), so that the log can tell what each attempt used. :class:`TurnRefused` when no client
    was started.

    What the turn leaves is written in an order that a stop of the Host can cut anywhere (:func:`recover`): the note of
    the process (``in_progress``) before the ledger opens its session; at its end the ledger's entry, then what the
    tools had used, then what the process left; and the turn's row in the one write that takes the note away.
    """
    if getattr(campaign, "evaluation", None):
        raise TurnRefused(("an_evaluation_of_given_programs_has_no_session",))  # before a login is named or a file is made
    started_at, started = clock(), time.monotonic()
    conversation.open(campaign.login_config)
    with conversation._turn_lock():
        state = conversation.state()
        if state["in_progress"] is not None:
            state = recover(conversation, ledger)
        if sum(1 for told in state["turns"] if told.get("ended") != "usage_hold") >= campaign.turns_allowed(conversation.role):
            raise TurnRefused(("the_turns_of_the_role_are_used_up",))
        start, reason = next_start(conversation, campaign, clock())
        prepared = None
        if start == "resume":
            prepared, refused = _prepare_resume(conversation, state)
            if refused is not None:
                start, reason = "fresh", f"resume_refused:{refused}"
        if start == "fresh" and dossier is None:
            raise TurnRefused(("a_fresh_start_needs_the_dossier", reason))
        turn = len(state["turns"]) + 1
        note = {"turn": turn, "stage": stage, "step": step, "step_attempt": step_attempt, "start_reason": reason, "turn_started_at": started_at,
                "message_sha256": hashlib.sha256(message.encode("utf-8")).hexdigest(), "read_only_tools": _read_only(tools), "tools_served": tools is not None}
        text = _launch(conversation, note, start, message, dossier, tools, campaign, ledger=ledger, system_prompt=system_prompt, client=client,
                       phase=phase, environment=environment, relay=relay, clock=clock, prepared=prepared)
        if (start == "resume" and _processes(conversation)[-1]["resume_refused_by_client"] and dossier is not None
                and not (_processes(conversation)[-1]["usage_hold"] and campaign.usage.get("at_seven_day_line") == "finish_turn")):  # the line was met: no second client
            text = _launch(conversation, note, "fresh", message, dossier, tools, campaign, ledger=ledger, system_prompt=system_prompt, client=client,
                           phase=phase, environment=environment, relay=relay, clock=clock, prepared=None, attempt=2)
        row = _end_turn(conversation, wall_s=round(time.monotonic() - started, 3), text=text)
        told = row["outputs"]
        return TurnResult(ended=row["ended"], usage=told["usage"], context_tokens=told["context_tokens"], last_request_at=told["last_request_at"],
                          session_id=row["session_id"], interrupted=row["interrupted"], turn=turn, start=row["start"], start_reason=reason,
                          budget_tokens=row["budget_tokens"], ledger_sessions=tuple(row["ledger_sessions"]), text=text, tools_connected=told["tools_connected"],
                          wall_s=row["wall_s"], external_s=row["external_s"], record=Path(row["record"]), usage_hold=row["usage_hold"],
                          response_limit_hits=told["response_limit_hits"], compactions=tuple(told["compactions"]))


def _read_only(tools: ToolSet | None) -> list[str]:
    """The names of the tools that say they change no state (``readOnlyHint``): what tells, from the record alone, whether a
    turn made progress (:func:`friday_one.task.calls_of_turn`)."""
    described = tools.describe() if tools is not None and hasattr(tools, "describe") else []
    return sorted(str(tool["name"]) for tool in described if (tool.get("annotations") or {}).get("readOnlyHint"))


def _processes(conversation: Conversation) -> list[dict[str, Any]]:
    """The ended processes of the turn in progress, as :func:`_settle_process` noted them."""
    return list((conversation.state()["in_progress"] or {}).get("processes") or ())


def _end_turn(conversation: Conversation, *, wall_s: float, text: str | None = None, recovered: bool = False) -> dict[str, Any]:
    """The turn's row, made of what its processes left, and the note of the turn taken away: one write of ``conversation.json``.

    ``complete``: the client ended the turn, or the Host ended it by its own rules, and everything it left is settled; else the
    Host stopped or failed under it and the turn is taken again. ``outputs``: what the step of the task's log holds of it."""
    state = conversation.state()
    begun = state["in_progress"]
    processes = list(begun.get("processes") or ())
    first, last = processes[0], processes[-1]
    usages = [process["usage"] for process in processes]
    usage = None if any(item is None for item in usages) else {name: sum(int(item[name]) for item in usages) for name in FIELDS}
    budget, full = (None, None) if usage is None else (budget_tokens(usage), full_usage_tokens(usage))
    complete = bool(last["complete"]) and not (recovered and last["resume_refused_by_client"])  # refused, and its fresh start not made: nothing was said
    start = first["start"] if len(processes) == 1 else f"{first['start']}_then_{last['start']}"
    external_s = round(sum(float(process["external_s"] or 0.0) for process in processes), 3)
    row = {"turn": begun["turn"], "stage": begun.get("stage"), "step": begun.get("step"), "step_attempt": begun.get("step_attempt"), "start": start,
           "start_reason": begun.get("start_reason"), "ended": last["ended"], "interrupted": bool(last["interrupted"]), "complete": complete,
           "session_id": state["session_id"], "ledger_sessions": [process["ledger_session"] for process in processes], "budget_tokens": budget, "full_tokens": full,
           "charged_from": [process["charged_from"] for process in processes], "usage_hold": last["usage_hold"], "started_at": begun.get("turn_started_at"),
           "wall_s": wall_s, "external_s": external_s, "record": str(Path(last["directory"]) / "turn.json"),
           "read_only_tools": begun.get("read_only_tools"), **({"recovered": True} if recovered else {})}
    row["outputs"] = {"ended": row["ended"], "usage": usage, "context_tokens": last["context_tokens"], "last_request_at": last["last_request_at"],
                      "session_id": row["session_id"], "interrupted": row["interrupted"], "start_mode": start, "start_reason": row["start_reason"],
                      "budget_tokens": budget, "full_tokens": full, "tools_connected": last["tools_connected"], "wall_s": wall_s, "external_s": external_s,
                      "text_sha256": last["text_sha256"] if text is None else hashlib.sha256(text.encode("utf-8")).hexdigest(),
                      "message_sha256": begun.get("message_sha256"), "response_limit_hits": sum(int(process.get("response_limit_hits") or 0) for process in processes),
                      "compactions": [dict(item) for process in processes for item in process.get("compactions") or ()]}
    state["turns"].append(row)
    state["in_progress"] = None
    conversation._save(state)
    return row


def _turn_directory(conversation: Conversation, turn: int, attempt: int) -> Path:
    """A folder of its own for one process's record: ``turns/NNN`` (``NNN-2`` for a turn's second process), or the next free
    ``-again-K`` of it when an earlier start of the same number was refused after its folder was made."""
    name = f"{turn:03d}" if attempt == 1 else f"{turn:03d}-{attempt}"
    for again in range(1, 10_000):
        directory = conversation.host_dir / "turns" / (name if again == 1 else f"{name}-again-{again}")
        try:
            directory.mkdir(parents=True, mode=0o700)
            return directory
        except FileExistsError:
            continue
    raise TurnRefused(("no_folder_is_left_for_the_record_of_the_turn",))


def _launch(conversation: Conversation, note: Mapping[str, Any], start: str, message: str, dossier: Any, tools: ToolSet | None, campaign: Any, *,
            ledger: UsageLedger, system_prompt: str, client: Any, phase: str, environment: Any, relay: Path, clock: Callable[[], float],
            prepared: Mapping[str, Any] | None, attempt: int = 1) -> str | None:
    """One client process of a turn, charged as one session of the ledger; its record is ``host/turns/NNN[-k]/turn.json``.
    What it left is in the note of the turn (:func:`_settle_process`); returned: the text it ended with."""
    turn = int(note["turn"])
    state = conversation.state()
    role = conversation.role
    binary = Path(client) if client is not None else Path(shutil.which("claude") or "/nonexistent/claude").resolve()
    if not binary.is_file():
        raise TurnRefused(("client_not_found",))
    home = roles.RoleHome(client_dir=binary.parent.parent, client_name=binary.name, config_dir=conversation.config_dir, host_dir=conversation.host_dir,
                          login_dir=roles.login_directory(conversation.config_dir))
    workspace = conversation.workspace
    reasons = ["workspace_is_not_a_directory"] if workspace.is_symlink() or not workspace.is_dir() else list(roles.overlaps(home, workspace))
    if not message.strip() and start != "fresh" or not system_prompt.strip():
        reasons.append("a_turn_needs_a_message_and_a_system_prompt")
    if reasons:
        raise TurnRefused(tuple(reasons))
    prompt = message
    if start == "fresh":
        text = dossier() if callable(dossier) else dossier
        if not isinstance(text, str) or not text.strip():
            raise TurnRefused(("the_dossier_is_empty",))
        prompt = text if not message.strip() else f"{text}\n\n{message}"
    resume = start == "resume"
    session_id = state["session_id"] if resume else str(uuid.uuid4())
    wall_clock_s = float(campaign.budgets["turn_wall_clock_s"][role])
    turn_tokens = int(campaign.budgets["turn_tokens"][role])
    defer_s = float(campaign.inline_wait_s) + DEFER_AFTER_INLINE_WAIT_S
    given_environment = dict(allowed_environment(environment))
    if tools is not None:
        given_environment.setdefault("MCP_TOOL_TIMEOUT", str(int((float(campaign.inline_wait_s) + 2 * DEFER_AFTER_INLINE_WAIT_S) * 1000)))
    pairs = allowed_environment(given_environment)

    version = roles.client_version(home, workspace)
    roles.require_subscription_login(home, workspace)
    directory = _turn_directory(conversation, turn, attempt)
    waits = _GpuWaits(conversation.tools_record)
    broker: Broker | None = None
    mcp_config: Path | None = None
    channel_dir = conversation.channel_dir
    try:
        if tools is not None:
            channel_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            if channel_dir.is_symlink() or channel_dir.stat().st_uid != os.getuid():
                raise TurnRefused(("tool_channel_is_not_a_directory_of_the_hosts",))
            os.chmod(channel_dir, 0o700)
            try:
                broker = Broker(tools, channel_dir, conversation.tools_record).start()
            except (OSError, ValueError) as error:
                raise TurnRefused((f"the_tool_server_cannot_start:{type(error).__name__}",)) from error
            refused = channel_refusals(channel_dir, workspace=workspace, home=home)
            if refused:
                raise TurnRefused(refused)
            mcp_config = directory / "mcp-config.json"
            mcp_config.write_text(json.dumps(mcp_configuration(), indent=2) + "\n", encoding="utf-8")
            os.chmod(mcp_config, 0o600)
        # Stopped where a turn reaches the role's turn tokens, as the launcher stops a session short of the allowance.
        room = ledger.room_tokens()
        request = roles.RoleRequest(role=role, phase=phase, prompt=prompt, system_prompt=system_prompt, workspace=workspace,
                                    wall_clock_s=wall_clock_s * 2 + defer_s + 30, estimate_tokens=turn_tokens, stop_margin_tokens=max(0, room - turn_tokens))
        base = roles.client_argv(request, {"experiment": {"model": campaign.model, "effort": campaign.effort}}, session_id, home)
        command = client_command(base, server=SERVER if tools is not None else None, resume=resume)
        argv = roles.sandbox_argv(home, workspace, [], passwd=roles._passwd(home))
        if home.login_dir is not None:
            hidden = directory / "hidden-file"  # stands in the sandbox for every file of the login directory that is not the login's own
            hidden.write_text("", encoding="utf-8")
            argv += login_masks(home.login_dir, hidden)
        if mcp_config is not None:
            argv += channel_binds(relay=Path(relay), mcp_config=mcp_config, channel_dir=channel_dir)
        for name, value in pairs:
            argv += ["--setenv", name, value]
        argv += command
        before = state["transcript"] if resume else None
        carried = _carried_in(state, before, campaign.model) if resume else None  # before the client runs: what it may carry in
        earlier_note = state["in_progress"]  # a turn's second process: the note that holds its first
        state["in_progress"] = {**note, "attempt": attempt, "start": start, "session_id": session_id, "ledger_session": None, "ledger_entries": len(ledger.entries),
                                "directory": str(directory), "started_at": clock(), "transcript_before": before, "tools_record_from": waits.start,
                                "model": campaign.model, "carried": carried, "running": True, "processes": list((earlier_note or {}).get("processes") or ())}
        conversation._save(state)  # before the ledger opens the session: one it opened and nobody noted is found by this
        try:
            ledger_session = ledger.start_session(role=role, phase=phase, model=campaign.model, effort=campaign.effort, estimate_tokens=turn_tokens,
                                                  claude_code_version=version)
        except LedgerRefusal as error:
            state["in_progress"] = earlier_note
            conversation._save(state)
            raise TurnRefused(tuple(f"ledger:{reason}" for reason in error.reasons)) from error
        state["in_progress"]["ledger_session"] = ledger_session
        conversation._save(state)
    except BaseException:
        if broker is not None:
            broker.stop()
        raise

    held: dict[str, Any] = {}
    past: dict[str, Any] = {}  # the first reading over the line of a longer window that the session went on from (``usage_line.ends_session``)
    readings: list[dict[str, Any]] = []
    running: list[subprocess.Popen] = []

    def on_rate_limit(event: dict[str, Any]) -> None:
        reading = usage_line.reading_of(event, at=clock(), source=f"{conversation.role} {conversation.task} turn {turn}")
        if reading is None:
            return
        try:
            usage_line.write(campaign, reading)
        except OSError as error:
            reading = {**reading, "not_written": type(error).__name__}
        readings.append(reading)
        reason = usage_line.hold_reason(campaign, reading)
        if reason and not held:
            ends = usage_line.ends_session(campaign, reading, first=len(readings) == 1 or stream.init is None)
            if ends is None:
                past.update(past or {"reason": reason, "at": reading["time"], "reading": len(readings)})
                return
            held.update(reason=ends, extra_usage=bool(reading["extra_usage"]))
            for process in running:
                _stop_client(process)  # at once, as a stop ends a session: the stream is read on to its end

    begun = state["in_progress"]
    stream = _TurnStream(clock, on_rate_limit=on_rate_limit)
    stopped = exit_code = None
    boundaries: list[dict[str, Any]] = []
    watch: _Watch | None = None
    try:
        with open(directory / "stream.jsonl", "xb") as kept, open(directory / "client.log", "xb") as log:
            process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, env={}, start_new_session=True)  # noqa: S603 - built here
            running.append(process)
            watch = _Watch(process, wall_clock_s=wall_clock_s, waits=waits, broker=broker, defer_s=defer_s)
            watch.start()
            try:
                assert process.stdin is not None
                with contextlib.suppress(BrokenPipeError):
                    process.stdin.write(prompt.encode("utf-8"))
                    process.stdin.close()
                stopped = roles._follow(process, stream, kept, request, ledger, campaign.model,
                                        at_a_boundary=roles._limit_observer(stream, workspace, directory / roles.RESPONSE_LIMIT_FILE, boundaries))
            finally:
                _stop_client(process)
                exit_code = process.wait()
                watch.done.set()
        if broker is not None:
            broker.stop()
        log_text = (directory / "client.log").read_text(encoding="utf-8", errors="replace")[-20_000:]
        # Stopped at a reading over the line when its result had come and it had not yet ended: the exit code is the Host's doing, not the client's.
        ended_with = 0 if held and stream.result is not None and exit_code == -signal.SIGKILL else exit_code
        status = "timeout" if watch.fired else roles.classify(stream, stopped=stopped, exit_code=ended_with, log_text=log_text)
        reported = None if stream.init is None else stream.init.get("session_id")
        # Decision 5 of track S: a client that names another session after --resume is followed; both ids are recorded.
        adopted = reported if isinstance(reported, str) and reported != session_id and _is_uuid(reported) else None
        transcript = _keep_transcript(conversation, adopted or session_id, directory, before)
        sent = None if transcript is None else roles.requests_sent(Path(transcript["part"]))
        if status == "ok" and sent is not None and any(effort != campaign.effort for effort in sent["efforts"]):
            status = "effort_mismatch"
        # The usage line: a turn the client ended itself before the stop took hold is the client's; its reading is on file
        # for the guard before the next turn.
        hold = dict(held) if held and stream.result is None else None
        if hold is not None:
            status = "extra_usage" if hold["extra_usage"] else "stopped_before_allowance"
    except BaseException:
        if broker is not None:
            broker.stop()
        recover(conversation, ledger, how="failed")  # as after a stop: charged, what the tools used kept, the turn's row written
        raise
    external_s, external_rows = waits.seconds()
    result = stream.result or {}
    tools_connected = None
    if tools is not None:
        servers = (stream.init or {}).get("mcp_servers") or []
        tools_connected = any(isinstance(server, dict) and server.get("name") == SERVER and server.get("status") == "connected" for server in servers)
    resume_refused = resume and stream.init is None and stream.result is None
    raw = {
        "attempt": attempt,
        "start": start,
        "exit_code": exit_code,
        "stopped": "turn_wall_clock" if watch.fired else stopped,
        "client_version": version,
        "effort_reported": None,
        "requests_sent": sent,
        "init": roles._init_summary(stream.init),
        "result": {key: result.get(key) for key in roles._RESULT_KEYS if key in result},
        "transcript": transcript,
        **({"session_id_requested": session_id, "session_id_reported": reported} if adopted else {}),
        **({"resume": dict(prepared or {}), "resume_refused_by_client": resume_refused} if resume else {}),
        "tools": None if broker is None else {"server": SERVER, "connected": tools_connected, "channel_dir": str(channel_dir), "counters": broker.counters()},
        "environment_added": dict(pairs),
        "wall_clock": {"limit_s": wall_clock_s, "external_s": round(external_s, 3), "external_rows": external_rows, "fired": watch.fired},
        "usage_line": {"rate_limit_events": stream.rate_limit_events, "readings": readings, "hold": hold, "held_after_the_result": bool(held) and hold is None,
                       **({"went_on_past_the_line": past} if past else {})},
        "turn_tokens": turn_tokens,
        **({"response_limit": {"hits": stream.limit_hits, "boundaries": boundaries}} if stream.limit_hits else {}),
    }
    text = result.get("result") if isinstance(result.get("result"), str) else None
    interrupted = watch.fired or stream.result is None or hold is not None
    _settle_process(conversation, ledger, begun, stream, status=status, interrupted=interrupted, complete=True, transcript=transcript, adopted=adopted,
                    accounts=None if tools is None else tools.accounts(), usage_hold=None if hold is None else hold["reason"], tools_connected=tools_connected,
                    external_s=external_s, resume_refused=resume_refused, text=text, raw=raw, argv=[part for part in argv if part != system_prompt])
    return text


def cut_usage(stream: Any, part: Path | None) -> tuple[dict[str, int], str]:
    """The usage to charge a process whose own figure cannot be had, and where it is from: what the stream showed
    (``stream``), else the replies the client wrote to its transcript (``transcript``), else the messages of the stream that
    did carry a usage (``stream_in_part``), else nothing (``nothing_seen``). The last two are a floor, not a count: a request in
    flight when the process was cut told nobody what it used. They are charged as they stand and named so on record: left
    uncounted in the ledger they would refuse every later session until an operator settled them by hand.

    A compaction of the context is a request no message shows; a process that ends counts it in ``modelUsage``. For one that was
    cut it is charged by what the client told of it (:func:`compaction_of`): the context it read, as cache reads, and what it left,
    as output (named ``..._and_compactions``). In the one case on record where the two could be compared,
    the context agreed closely and more output was told than had been used."""
    usage, source = _cut_usage(stream, part)
    told = [item for item in getattr(stream, "compactions", ()) if item["tokens_before"] is not None or item["tokens_after"] is not None]
    for item in told:
        usage["cache_read_input_tokens"] += int(item["tokens_before"] or 0)
        usage["output_tokens"] += int(item["tokens_after"] or 0)
    return usage, f"{source}_and_compactions" if told else source


def _cut_usage(stream: Any, part: Path | None) -> tuple[dict[str, int], str]:
    if stream.stream_usage is not None:
        return dict(stream.stream_usage), "stream"
    replies: dict[str, dict[str, int]] = {}
    if part is not None and part.is_file():
        for line in _rows(part):
            message = line.get("message") if line.get("type") == "assistant" else None
            if isinstance(message, Mapping):
                with contextlib.suppress(UsageIncomplete):
                    replies[str(message.get("id"))] = normal_usage(message.get("usage"))
    if replies:
        return {name: sum(usage[name] for usage in replies.values()) for name in FIELDS}, "transcript"
    seen = list(getattr(stream, "_usage_by_message", {}).values())
    return {name: sum(int(usage[name]) for usage in seen) for name in FIELDS}, "stream_in_part" if seen else "nothing_seen"


def usage_on_record(end: Mapping[str, Any]) -> tuple[dict[str, int], str]:
    """What the records kept of a session whose ledger entry ``end`` counted nothing (framework_one 1.0 left it so): its stream
    and the replies of its transcript, by the rule of :func:`cut_usage`."""
    raw = end.get("raw") if isinstance(end.get("raw"), Mapping) else {}
    stream, file = _TurnStream(), Path(str(raw.get("stream_file") or "/nonexistent"))
    if file.is_file():
        for line in file.read_text(encoding="utf-8", errors="replace").split("\n"):  # a line ends at a newline alone
            if line.strip():
                stream.feed(line)
    transcript = raw.get("transcript") if isinstance(raw.get("transcript"), Mapping) else {}
    return cut_usage(stream, Path(transcript["part"]) if transcript.get("part") else None)


def _settle_process(conversation: Conversation, ledger: UsageLedger, begun: Mapping[str, Any], stream: Any, *, status: str, interrupted: bool, complete: bool,
                    transcript: Mapping[str, Any] | None, accounts: Mapping[str, Any] | None, raw: Mapping[str, Any], adopted: str | None = None,
                    usage_hold: str | None = None, tools_connected: bool | None = None, external_s: float = 0.0, resume_refused: bool = False,
                    text: str | None = None, argv: list[str] | None = None) -> dict[str, Any]:
    """What one ended process leaves: its charge in the ledger (once: a session the ledger closed already keeps its charge),
    what the tools had used, the conversation it goes on from, and in the note of the turn what the turn's row is made of.
    The one way a process ends, whether its client ended it, the Host failed under it, or a restart found it."""
    state = conversation.state()
    resume, session_id, directory = begun["start"] == "resume", begun["session_id"], Path(begun["directory"])
    final_id = adopted or session_id
    earlier = int(state["prompt_tokens_by_session"].get(final_id, 0)) if resume else 0
    model = stream.model or begun.get("model") or ""
    # The process's own usage (usage_reading): not the result's modelUsage as it stands, which a resumed session carries on.
    carried = [(name, models) for name, models in begun["carried"]] if begun.get("carried") is not None else None
    if resume and carried is None:  # a note of framework_one 1.0, which kept no candidates
        carried = _carried_in(state, begun.get("transcript_before"), model)
    reading = usage_reading(stream.result, stream.stream_usage, earlier, carried=carried, model=model)
    usage, reconciled, charged_from = reading["charge"]["usage"], reading["charge"]["reconciled"], reading["charge"]["from"]
    if usage is None:
        part = None if transcript is None else Path(transcript["part"])
        (usage, charged_from), reconciled = cut_usage(stream, part), False
    raw = {"session_id": final_id, "conversation": str(conversation.dir), "turn": begun["turn"], "step": begun.get("step"), "step_attempt": begun.get("step_attempt"),
           "model_reported": stream.model, "stream_usage": stream.stream_usage, "usage_reading": reading, "charged_from": charged_from,
           "stream_file": str(directory / "stream.jsonl"), **({"compactions": stream.compactions} if stream.compactions else {}), **raw}
    session = begun["ledger_session"]
    if session in ledger.open_sessions:
        ledger.end_session(session, status=status, usage=usage, reconciled=reconciled, raw=raw)
    else:  # a stop fell between the ledger's entry and the conversation's: the entry stands
        ended = next((entry for entry in reversed(ledger.entries) if entry["entry"] == "session_end" and entry["session"] == session), None)
        if ended is not None and ended.get("usage") is not None:
            usage, charged_from = {name: int(ended["usage"][name]) for name in FIELDS}, "ledger_entry"
    if accounts is not None:
        conversation.save_accounts(accounts)
    if resume_refused:
        state["resume_refused_for"] = session_id  # the next turn starts afresh, by the rule's fallback (design §4)
    elif complete or transcript is not None:
        if final_id != state["session_id"] and final_id not in state["session_ids"]:
            state["session_ids"].append(final_id)
        state["session_id"] = final_id
        if transcript is not None:
            state["transcript"] = {key: transcript[key] for key in ("session_id", "folder", "bytes", "sha256", "kept", "side_kept")}
        if stream.last_request_at is not None:
            state["last_request_at"] = stream.last_request_at
        if stream.context_tokens is not None or (complete and begun["start"] != "resume"):
            state["context_tokens"] = stream.context_tokens
        seen = stream.stream_usage
        if seen is not None:
            state["prompt_tokens_by_session"][final_id] = earlier + seen["input_tokens"] + seen["cache_creation_input_tokens"] + seen["cache_read_input_tokens"]
    if not resume_refused:
        _remember(state, final_id, reading, usage, model)
    summary = {"attempt": begun.get("attempt", 1), "start": begun["start"], "status": status, "ended": "usage_hold" if usage_hold is not None else status, "usage_hold": usage_hold,
               "usage": usage, "charged_from": charged_from, "ledger_session": session, "context_tokens": stream.context_tokens, "response_limit_hits": stream.limit_hits, "compactions": stream.compactions, "last_request_at": stream.last_request_at,
               "interrupted": bool(interrupted), "complete": bool(complete), "tools_connected": tools_connected, "external_s": external_s, "directory": str(directory),
               "resume_refused_by_client": bool(resume_refused), "text_sha256": None if text is None else hashlib.sha256(text.encode("utf-8")).hexdigest()}
    state["in_progress"] = {**begun, "running": False, "processes": [*(begun.get("processes") or ()), summary]}
    conversation._save(state)
    record = {**summary, "budget_tokens": budget_tokens(usage), "argv_without_prompt": argv, **raw}
    if directory.is_dir():
        (directory / "turn.json").write_text(json.dumps(record, indent=1, default=str) + "\n", encoding="utf-8")
    return summary


def _is_uuid(text: str) -> bool:
    try:
        return str(uuid.UUID(text)) == text
    except ValueError:
        return False


# ------------------------------------------------------------------------------ after the Host stopped mid-turn
def recover(conversation: Conversation, ledger: UsageLedger, *, how: str = "stopped") -> dict[str, Any]:
    """Close a turn the Host did not see to its end: it was stopped while the client ran (``how="stopped"``), or it failed
    (``"failed"``, called where it failed). Returns the new state; again, it changes nothing.

    By how far the turn had come: no client was started (a session the ledger had opened is closed with nothing used, and the
    attempt is no turn: no row is written); the client was cut (charged what is known of its usage, :func:`cut_usage`, the
    transcript taken as it was left, the turn recorded as cut, to be taken again); the client had ended with its result (the
    process is settled as any other and the turn is complete, not taken again); or the process was settled and only the turn's row
    was missing. In every case what the tools had used is kept (``quota.json``) before the note of the turn is taken away. The
    client died with the Host (the sandbox dies with its parent)."""
    state = conversation.state()
    begun = state["in_progress"]
    if begun is None:
        return state
    directory = Path(begun["directory"])
    stream_file = directory / "stream.jsonl"
    session = begun.get("ledger_session")
    if session is None:  # the ledger may have opened it and the note of it was never written: the role's one session open since then
        opened = [entry["session"] for entry in ledger.entries[int(begun.get("ledger_entries") or 0):]
                  if entry["entry"] == "session_start" and entry["role"] == conversation.role and entry["session"] in ledger.open_sessions]
        session = opened[0] if opened else None
        begun = {**begun, "ledger_session": session}
    if begun.get("running", True) and not stream_file.is_file():  # the stream's file is made before the client is: none was started
        if session is not None and session in ledger.open_sessions:
            ledger.end_session(session, status="failed_to_start", usage=dict.fromkeys(FIELDS, 0), reconciled=False,
                               raw={"no_client_was_started": True, "session_id": begun["session_id"], "turn": begun["turn"], "conversation": str(conversation.dir)})
        conversation.save_accounts(conversation.accounts() or {})
        if begun.get("processes"):  # a refused resume before it, charged: the turn has a row
            state["in_progress"] = {**begun, "running": False}
            conversation._save(state)
            _end_turn(conversation, wall_s=_since(begun, directory), recovered=True)
        else:
            state["in_progress"] = None
            conversation._save(state)
        return conversation.state()
    if begun.get("running", True):
        stream = _TurnStream()
        for line in stream_file.read_text(encoding="utf-8", errors="replace").split("\n"):  # a line ends at a newline alone
            if line.strip():
                stream.feed(line)
        if stream.last_request_at is not None:
            stream.last_request_at = stream_file.stat().st_mtime  # the stream's last line was written at or after the last request
        transcript = _keep_transcript(conversation, begun["session_id"], directory, begun.get("transcript_before"))
        log_file, status = directory / "client.log", "error"
        complete = stream.result is not None and how == "stopped"  # the client had ended the turn itself; only the Host's records of it were missing
        if complete:
            log_text = log_file.read_text(encoding="utf-8", errors="replace")[-20_000:] if log_file.is_file() else ""
            status = roles.classify(stream, stopped=None, exit_code=0, log_text=log_text)
        servers = (stream.init or {}).get("mcp_servers") or []
        connected = any(isinstance(server, dict) and server.get("name") == SERVER and server.get("status") == "connected" for server in servers)
        text = (stream.result or {}).get("result")
        _settle_process(conversation, ledger, begun, stream, status=status, interrupted=not complete, complete=complete, transcript=transcript,
                        accounts=conversation.accounts(), external_s=_GpuWaits.of(conversation.tools_record, begun.get("tools_record_from", 0)),
                        tools_connected=connected if begun.get("tools_served") else None,
                        text=text if isinstance(text, str) else None,
                        raw={"interrupted": True, **({"recovered_after_the_host_stopped": True} if how == "stopped" else {"the_host_failed": True}), "start": begun["start"],
                             "result": {key: stream.result.get(key) for key in roles._RESULT_KEYS if key in stream.result} if stream.result else {}, "transcript": transcript})
    _end_turn(conversation, wall_s=_since(begun, directory), recovered=True)
    return conversation.state()


def _since(begun: Mapping[str, Any], directory: Path) -> float:
    """The seconds from the turn's start to the last line of its stream: what is known of the wall clock of a cut turn."""
    file, began = directory / "stream.jsonl", begun.get("turn_started_at") or begun.get("started_at")
    return round(max(0.0, file.stat().st_mtime - float(began)), 3) if file.is_file() and began is not None else 0.0


# ------------------------------------------------------------------------------ the charges of a ledger, read again
def recount(ledger_path: Path | str, *, transcripts: bool = True) -> dict[str, Any]:
    """The charges of an existing sessions ledger read again by the rule of :func:`usage_reading`; the ledger is only read.

    Its ``session_end`` rows are taken in order, each with the carried-in candidates its turn would have had: the
    client's last ``cost-state`` in the session's transcript before the process (the Host's copy, ``raw.transcript.kept``,
    below ``part_from_byte``; ``transcripts=False`` leaves it out), then the ``modelUsage`` of the session's last result
    on the ledger, with the stream usage of the processes cut since. A process without a result keeps the ledger's usage
    (its stream's). Returned: each process's charge as written and as read again, and the totals of budget and full
    tokens, overall and by role. ``python -m friday_one.sessions <ledger>`` prints it."""
    rows = [json.loads(line) for line in Path(ledger_path).read_text(encoding="utf-8").split("\n") if line.strip()]
    role_of = {row["session"]: row.get("role") for row in rows if row.get("entry") == "session_start" and "session" in row}
    memory: dict[str, Any] = {"session_id": None, "model_usage_by_session": {}}
    processes = []
    for row in rows:
        if row.get("entry") != "session_end":
            continue
        raw = row.get("raw") if isinstance(row.get("raw"), Mapping) else {}
        written = raw.get("usage_reading") if isinstance(raw.get("usage_reading"), Mapping) else {}
        session_id, model = raw.get("session_id"), str(raw.get("model_reported") or "")
        result = raw.get("result") if isinstance(raw.get("result"), Mapping) and raw.get("result") else None
        carried = None
        if raw.get("start") == "resume" and session_id:
            memory["session_id"] = session_id
            transcript = raw.get("transcript") if isinstance(raw.get("transcript"), Mapping) else {}
            before = None
            if transcripts and transcript.get("kept") and transcript.get("part_from_byte"):
                before = {"kept": transcript["kept"], "bytes": transcript["part_from_byte"], "session_id": transcript.get("session_id")}
            carried = _carried_in(memory, before, model)
        if result is None:
            usage = row.get("usage") if isinstance(row.get("usage"), Mapping) else None
            again: dict[str, Any] = {"model_usage": None, "model_usage_reads_as": "absent", "carried_in": None, "beyond_result_usage": None,
                                     "charge": {"from": "ledger_usage", "usage": usage, "budget_tokens": row.get("budget_tokens"),
                                                "full_usage_tokens": row.get("full_usage_tokens"), "reconciled": False}}
        else:
            again = usage_reading(result, written.get("stream_usage") or raw.get("stream_usage"), int(written.get("earlier_prompt_tokens") or 0),
                                  carried=carried, model=model)
            usage = again["charge"]["usage"]
        if session_id:
            _remember(memory, session_id, again, usage, model)
        processes.append({"session": row.get("session"), "role": role_of.get(row.get("session")), "conversation": raw.get("conversation"),
                          "turn": raw.get("turn"), "start": raw.get("start"), "status": row.get("status"),
                          "charged_budget_tokens": row.get("budget_tokens"), "charged_full_tokens": row.get("full_usage_tokens"),
                          "own_budget_tokens": again["charge"]["budget_tokens"], "own_full_tokens": again["charge"]["full_usage_tokens"],
                          "from": again["charge"]["from"], "model_usage_reads_as": again["model_usage_reads_as"],
                          "carried_from": (again.get("carried_in") or {}).get("from"), "reconciled": again["charge"]["reconciled"],
                          "beyond_result_usage": again.get("beyond_result_usage")})

    def totals(chosen: list[dict[str, Any]]) -> dict[str, Any]:
        return {"processes": len(chosen), **{key: sum(int(item[key] or 0) for item in chosen)
                                             for key in ("charged_budget_tokens", "charged_full_tokens", "own_budget_tokens", "own_full_tokens")},
                "uncounted": sum(1 for item in chosen if item["own_budget_tokens"] is None)}

    by_role = {str(role): totals([item for item in processes if item["role"] == role]) for role in sorted({str(item["role"]) for item in processes})}
    return {"ledger": str(ledger_path), "processes": processes, "totals": totals(processes), "by_role": by_role}


if __name__ == "__main__":
    import sys

    print(json.dumps(recount(sys.argv[1], transcripts="--no-transcripts" not in sys.argv[2:]), indent=1))
