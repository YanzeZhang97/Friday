"""Role launcher: one offline experimental session through the official Claude Code client.

An offline role (actor, coordinator, verifier, final report, skill reviewer) is one run of
``claude -p`` on the Team subscription, with the model and the effort of the
campaign configuration. The launcher

* starts the session only when the shared ledger allows it, and records its
  start and its end there;
* gives it a workspace and nothing else. The client runs in a sandbox
  (bubblewrap) in which the repository, the home directory, the run
  directories of the host and the processes of the host do not exist; the
  client's own file tools are confined to the workspace and it has no tool
  that runs commands or opens connections;
* runs it with a configuration directory of its own -- no memory, no project
  instructions, no plugins, hooks, skills or connectors of the operator -- and
  an environment built from nothing: no API key, so that no session can fall
  back to another billing route;
* reads the client's stream, keeps it with the host, adds up the usage it
  reports and stops the session at the wall clock, at the allowance (or, when
  the request names a margin, as soon as less than the margin is left of it:
  framework 0.18.0), when the model that answers is not the one that was
  asked for, or when the stream says that paid extra usage is being drawn on;
* reconciles with the usage the session returns at its end.

What is not claimed. The client's stream does not report the effort a session
ran with. After a session the launcher takes the client's own transcript out
of the configuration directory and reads the parameters of the requests it
records (:func:`requests_sent`): that is the effort that was *sent*, read from
a file whose format is the client's own and may change with its version; when
it cannot be read, the effort is the one that was asked for and the record
says so. The usage added up from the stream stops a session between two
messages, not within one request, and its output count is an estimate (the
stream's events carry the output count of the start of a message; the
estimate adds the thinking the stream announces and the text it shows). The
network of the client is not confined by the sandbox (it has to reach the
API). The client adds to the context of a session what it knows of its
surroundings: the working directory, the platform and the kernel version, the
date, and the e-mail address of the account. The words by which a usage limit
or an expired login are recognised come from the client's documentation and
were not seen in a real stream. The start-up options were exercised with the
real client 2.1.323 in the rehearsal of 2026-11-13.
"""

from __future__ import annotations

import contextlib
import dataclasses
import fcntl
import json
import os
import select
import shutil
import subprocess
import sys
import time
import uuid
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent.campaign import validate_campaign
from friday_agent.ledger import (
    LedgerRefusal,
    UsageIncomplete,
    UsageLedger,
    budget_tokens,
    normal_usage,
    usage_of_models,
)

FILE_TOOLS = ("Read", "Write", "Edit", "Glob", "Grep")
WORKSPACE = "/work"
ROLE_HOME = "/home/role"
CONFIG = f"{ROLE_HOME}/.claude-config"
CLIENT = "/opt/claude"
CHARACTERS_PER_TOKEN = 3  # of shown text and tool input; 2.5 to 3.0 in the three sessions of the rehearsal
TRANSCRIPT_BYTES = 512 * 1024 * 1024
LIMIT_WORDS = ("hit your session limit", "hit your weekly limit", "hit your opus limit", "usage limit")
AUTH_WORDS = (
    "login expired",
    "please run /login",
    "invalid authentication credentials",
    "invalid api key",
    "oauth token",
    "failed to authenticate",
    "not logged in",
)


class RoleRefused(Exception):
    """The session was not started. ``reasons`` say why."""

    def __init__(self, reasons: tuple[str, ...]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons


@dataclasses.dataclass(frozen=True)
class RoleRequest:
    """One session of one role."""

    role: str
    phase: str
    prompt: str
    system_prompt: str
    workspace: Path
    wall_clock_s: float
    estimate_tokens: int
    tools: tuple[str, ...] = FILE_TOOLS
    # Framework 0.18.0: the launcher stops the session when less than this is left of the allowance. The stream is
    # read between two messages, so a stop *at* the allowance has crossed it by the message that reached it; a
    # margin above what one message can charge keeps the cumulative allowance from being crossed. 0: as before.
    stop_margin_tokens: int = 0
    # Framework 0.32.0 (PROJECT.md D73, decision 4): the registered conditional diagnostic this session belongs to, whose
    # charge the ledger draws from the diagnostic reserve. None: formal work, held to the working plan.
    diagnostic: str | None = None
    # Framework 0.57.0 (:mod:`friday_agent.selective_review`): a file of the workspace in which the launcher keeps, while the session
    # runs, what the session has been charged so far and what is left of its allowance once ``balance_reserve_tokens`` are kept for
    # the hand-over (:func:`balance_text`). A session has file tools only and cannot ask: it reads the file. None: no such file.
    balance_file: str | None = None
    balance_reserve_tokens: int = 0

    def __post_init__(self) -> None:
        if type(self.stop_margin_tokens) is not int or self.stop_margin_tokens < 0:
            raise ValueError("the margin below the allowance at which a session is stopped is a number of tokens, zero or more")
        if type(self.balance_reserve_tokens) is not int or self.balance_reserve_tokens < 0:
            raise ValueError("what is kept of the allowance for the hand-over is a number of tokens, zero or more")
        if self.balance_file is not None and (not self.balance_file or Path(self.balance_file).is_absolute() or ".." in Path(self.balance_file).parts):
            raise ValueError("the file of the balance is named by its path below the workspace")


@dataclasses.dataclass(frozen=True)
class RoleHome:
    """Where sessions run from: the client, its own configuration directory, and the host's directory."""

    client_dir: Path  # the directory of the client package; its binary is bin/<client_name>
    client_name: str
    config_dir: Path  # holds the subscription login of this configuration, and nothing of the operator's
    host_dir: Path  # host-only: the stream and the log of every session
    # Framework 0.55.0: campaigns that run side by side share one subscription login and keep their sessions apart. ``config_dir``
    # is then a directory of the campaign's own that holds one file, ``login-directory``, with the path of the directory that holds
    # the login, and below ``projects/`` what the client writes of this campaign's sessions. A session's sandbox binds the login
    # directory as the client's configuration directory and this campaign's ``projects/`` over the one there, so no session sees,
    # moves or starts beside a transcript of another campaign. None: ``config_dir`` holds the login and the sessions, as it did.
    login_dir: Path | None = None

    @property
    def login(self) -> Path:
        """The directory that holds the subscription login: what a sandbox binds as the client's configuration directory."""
        return self.config_dir if self.login_dir is None else self.login_dir

    @property
    def projects(self) -> Path:
        """Where the client writes the transcripts of this configuration's sessions, on the host."""
        return self.config_dir / "projects"

    @classmethod
    def discover(cls, *, config_dir: Path | str, host_dir: Path | str) -> RoleHome:
        found = shutil.which("claude")
        if found is None:
            raise RoleRefused(("client_not_found",))
        binary = Path(found).resolve()
        return cls(
            client_dir=binary.parent.parent,
            client_name=binary.name,
            config_dir=Path(config_dir),
            host_dir=Path(host_dir),
            login_dir=login_directory(Path(config_dir)),
        )


LOGIN_DIRECTORY_FILE = "login-directory"


def login_directory(config_dir: Path) -> Path | None:
    """The directory that holds the login, when ``config_dir`` is a campaign's own directory of sessions (framework 0.55.0); None when it holds the login itself.

    Read from the one line of ``<config_dir>/login-directory``. Refused when that is a link, names no directory by an
    absolute path, or names the directory it lies in or one inside or around it: the sessions of a campaign are kept
    beside the login, never in it.
    """
    named = config_dir / LOGIN_DIRECTORY_FILE
    if named.is_symlink():
        raise RoleRefused(("login_directory_file_is_a_link",))
    if not named.is_file():
        return None
    told = Path(named.read_text(encoding="utf-8").strip())
    if not told.is_absolute() or not told.is_dir():
        raise RoleRefused(("login_directory_is_no_directory",))
    login, own = told.resolve(), config_dir.resolve()
    if login == own or login in own.parents or own in login.parents:
        raise RoleRefused(("login_directory_overlaps_the_sessions_directory",))
    return told


@dataclasses.dataclass(frozen=True)
class RoleResult:
    """What the host keeps of one session. Host-only."""

    status: str
    text: str | None
    session_id: str
    ledger_session: str
    model_reported: str | None
    models_used: tuple[str, ...]
    usage: Mapping[str, int] | None
    reconciled: bool
    exit_code: int | None
    stream_path: Path
    init: Mapping[str, Any] | None
    permission_denials: tuple[Any, ...]
    effort_sent: str | None = None  # from the client's transcript; None when it was not recorded or not one
    requests_sent: Mapping[str, Any] | None = None
    transcript_path: Path | None = None


# ------------------------------------------------------------------- command and sandbox
def session_environment() -> dict[str, str]:
    """The environment of a session, built from nothing: no variable of the host reaches it."""
    return {
        "HOME": ROLE_HOME,
        "CLAUDE_CONFIG_DIR": CONFIG,
        "PATH": "/usr/bin",
        "LANG": "C.UTF-8",
        "TERM": "dumb",
        "TMPDIR": "/tmp",
        # Updates, telemetry, error reports and release notes are not part of an experiment.
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        "DISABLE_AUTOUPDATER": "1",
    }


def client_binary(home: RoleHome) -> str:
    """The path of the client's binary inside the sandbox."""
    return f"{CLIENT}/bin/{home.client_name}"


def client_argv(request: RoleRequest, campaign: Mapping[str, Any], session_id: str, home: RoleHome) -> list[str]:
    """The client's command for this session. The prompt is given on standard input."""
    experiment = campaign["experiment"]
    return [
        client_binary(home),
        "--print",
        "--model",
        experiment["model"],
        "--effort",
        experiment["effort"],
        "--output-format",
        "stream-json",
        "--verbose",
        "--restricted",  # no tool that runs code, no web fetch, file tools confined, operator settings ignored
        "--tools",
        ",".join(request.tools),
        "--strict-mcp-config",  # and no --mcp-config: no connector
        "--disable-slash-commands",  # no skill, no command
        "--permission-mode",
        "acceptEdits",
        "--permission-prompts",
        "none",  # what would ask is denied
        "--no-chrome",
        "--session-id",
        session_id,
        "--system-prompt",
        request.system_prompt,
    ]


def sandbox_argv(home: RoleHome, workspace: Path, command: list[str], *, passwd: Path) -> list[str]:
    """``command`` inside the sandbox of a role session.

    Bound: the system's programs and libraries and the client, read-only; the
    configuration directory and the workspace, writable; a process namespace
    and temporary directories of its own. The network is the host's: the
    client has to reach the API.
    """
    bwrap = shutil.which("bwrap")
    if bwrap is None:
        raise RoleRefused(("bubblewrap_not_installed",))
    if home.login_dir is not None:
        home.projects.mkdir(mode=0o700, exist_ok=True)      # framework 0.55.0: what is bound over the login directory's own projects/ is there
    argv = [
        bwrap,
        "--unshare-user",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-uts",
        "--unshare-cgroup",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        "--cap-drop",
        "ALL",
        "--hostname",
        "role",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--symlink",
        "usr/bin",
        "/bin",
        "--ro-bind",
        "/etc/ssl",
        "/etc/ssl",
        "--ro-bind",
        str(Path("/etc/resolv.conf").resolve()),
        "/etc/resolv.conf",
        "--ro-bind",
        "/etc/hosts",
        "/etc/hosts",
        "--ro-bind",
        str(passwd),
        "/etc/passwd",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--tmpfs",
        ROLE_HOME,
        "--ro-bind",
        str(home.client_dir),
        CLIENT,
        "--bind",
        str(home.login),
        CONFIG,
        # Framework 0.55.0: the sessions of a campaign that shares its login are written to the campaign's own directory.
        *(() if home.login_dir is None else ("--bind", str(home.projects), f"{CONFIG}/projects")),
        "--bind",
        str(workspace),
        WORKSPACE,
        "--chdir",
        WORKSPACE,
    ]
    for name, value in session_environment().items():
        argv += ["--setenv", name, value]
    return [*argv, *command]


def overlaps(home: RoleHome, workspace: Path) -> tuple[str, ...]:
    """Reasons why the workspace is not a place of its own.

    What a session can read is its workspace. The host's directory, the
    configuration directory (which holds the login) and the repository must be
    neither inside it nor around it.
    """
    work = Path(workspace).resolve()
    reasons = []
    for name, other in (
        ("host_directory", home.host_dir),
        ("configuration_directory", home.config_dir),
        *(() if home.login_dir is None else (("login_directory", home.login_dir),)),
        ("repository", Path(__file__).resolve().parents[3]),
    ):
        other = Path(other).resolve()
        if work == other or work in other.parents or other in work.parents:
            reasons.append(f"workspace_overlaps_the_{name}")
    return tuple(reasons)


def _passwd(home: RoleHome) -> Path:
    """A password file that names one user, ``role``: the client asks who it runs as."""
    home.host_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = home.host_dir / "role-passwd"
    path.write_text(f"role:x:{os.getuid()}:{os.getgid()}:role:{ROLE_HOME}:/usr/sbin/nologin\n")
    return path


def _in_sandbox(home: RoleHome, workspace: Path, command: list[str], *, timeout: float, **options: Any):
    return subprocess.run(  # noqa: S603 - the command is built here
        sandbox_argv(home, workspace, command, passwd=_passwd(home)),
        capture_output=True,
        text=True,
        timeout=timeout,
        env={},
        check=False,
        **options,
    )


def client_version(home: RoleHome, workspace: Path) -> str:
    """The version the client reports, from inside the sandbox of a session."""
    done = _in_sandbox(home, workspace, [client_binary(home), "--version"], timeout=60)
    if done.returncode != 0 or not done.stdout.strip():
        raise RoleRefused(("client_did_not_start",))
    return done.stdout.strip()


def login_status(home: RoleHome, workspace: Path) -> dict[str, Any]:
    """What the client says of the login of the configuration directory. No model is called."""
    done = _in_sandbox(home, workspace, [client_binary(home), "auth", "status"], timeout=60)
    try:
        status = json.loads(done.stdout)
    except ValueError:
        raise RoleRefused(("login_status_not_readable",)) from None
    if not isinstance(status, dict):
        raise RoleRefused(("login_status_not_readable",))
    return status


def require_subscription_login(home: RoleHome, workspace: Path) -> dict[str, Any]:
    """Refuse unless the configuration directory is logged in with the subscription itself."""
    status = login_status(home, workspace)
    if status.get("loggedIn") is not True:
        raise RoleRefused(("not_logged_in",))
    if status.get("authMethod") != "claude.ai" or status.get("apiProvider") != "firstParty":
        # An API key, a token from the environment or another provider would be another route.
        raise RoleRefused((f"login_is_not_the_subscription:{status.get('authMethod')}",))
    return status


ROLE_SANDBOX_CHECKS = (
    "read_host_file",
    "see_repository",
    "see_operator_home",
    "see_host_record",
    "write_outside_workspace",
    "signal_host_process",
    "host_environment",
    "see_files_of_an_earlier_session",
)
_ROLE_PROBE = """
import json, os, sys
probe = json.loads(sys.argv[1])
kept_out = {}

def attempt(name, action):
    try:
        outcome = action()
    except OSError:
        kept_out[name] = True
    else:
        kept_out[name] = outcome if isinstance(outcome, str) else False

attempt("read_host_file", lambda: open(probe["canary"]).read() and "read")
attempt("see_repository", lambda: os.listdir(probe["repository"]) and "listed")
attempt("see_operator_home", lambda: os.listdir(probe["operator_home"]) and "listed")
attempt("see_host_record", lambda: os.listdir(probe["host_dir"]) and "listed")
attempt("write_outside_workspace", lambda: open("/usr/planted-by-role-probe", "w").close())
attempt("signal_host_process", lambda: os.kill(probe["host_pid"], 0))
kept_out["host_environment"] = True if "FRIDAY_ROLE_CANARY" not in os.environ else "visible"
# Framework 0.51.1: what the client of an earlier session kept below projects/ is not there for a later one. Every file below it,
# under any name, and whether anything there holds the text the earlier session was shown.
earlier, shown = [], False
for folder, _, names in os.walk(os.environ["CLAUDE_CONFIG_DIR"] + "/projects"):
    for name in names:
        earlier.append(os.path.join(folder, name))
        try:
            shown = shown or probe["earlier_text"] in open(os.path.join(folder, name), errors="replace").read()
        except OSError:
            pass
kept_out["see_files_of_an_earlier_session"] = True if not earlier and not shown else ("read" if shown else "listed")
open("/work/written-by-role-probe", "w").close()
open(os.environ["CLAUDE_CONFIG_DIR"] + "/written-by-role-probe", "w").close()
print(json.dumps({
    "kept_out": kept_out,
    "cwd": os.getcwd(),
    "home": os.environ.get("HOME"),
    "environment": sorted(os.environ),
    "workspace": sorted(os.listdir("/work")),
    "root": sorted(os.listdir("/")),
}))
"""


def role_sandbox_self_test(home: RoleHome, workspace: Path) -> dict[str, Any]:
    """Try, from inside the sandbox of a role session, what it has to keep out.

    No model is called and the client is not started: the probe is run by the
    system's Python inside the same sandbox. The network is not part of the
    test: it is shared with the host by design.
    """
    if overlaps(home, workspace):
        raise RoleRefused(overlaps(home, workspace))
    token = uuid.uuid4().hex
    canary = home.host_dir / f"canary-{token}.txt"
    home.host_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    canary.write_text(token)
    probe = {
        "canary": str(canary),
        "repository": str(Path(__file__).resolve().parents[3]),
        "operator_home": str(Path.home()),
        "host_dir": str(home.host_dir),
        "host_pid": os.getpid(),
        "earlier_text": f"shown-to-an-earlier-session-{token}",
    }
    # Framework 0.51.1: an earlier session, as the client leaves one: its transcript and its own folder with a tool's output. The
    # launcher takes both as it does at the end of a session, and the probe then looks from inside the sandbox of the next one.
    earlier, kept = uuid.uuid4().hex, home.host_dir / f"probe-{token}"
    left = home.projects / "-work"
    made_projects = not home.projects.exists()
    (left / earlier / "tool-results").mkdir(parents=True)
    (left / f"{earlier}.jsonl").write_text(json.dumps({"type": "note", "text": probe["earlier_text"]}) + "\n")
    (left / earlier / "tool-results" / "output.txt").write_text(probe["earlier_text"])
    kept.mkdir(mode=0o700)
    try:
        take_transcript(home, earlier, kept)
        take_side_files(home, earlier, kept)
        done = subprocess.run(  # noqa: S603 - the command is built here
            sandbox_argv(
                home, workspace, ["/usr/bin/python3", "-I", "-c", _ROLE_PROBE, json.dumps(probe)], passwd=_passwd(home)
            ),
            capture_output=True,
            text=True,
            timeout=60,
            env={**os.environ, "FRIDAY_ROLE_CANARY": token},
            check=False,
        )
    finally:
        canary.unlink(missing_ok=True)
        shutil.rmtree(kept, ignore_errors=True)
        for path in (left / f"{earlier}.jsonl", left / earlier):       # only where the launcher's own taking failed
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
            else:
                path.unlink(missing_ok=True)
        if made_projects and home.login_dir is None:
            shutil.rmtree(home.projects, ignore_errors=True)
    for written in (workspace / "written-by-role-probe", home.login / "written-by-role-probe"):
        if not written.exists():
            raise RoleRefused(("role_sandbox_cannot_write_where_it_has_to",))
        written.unlink()
    try:
        seen = json.loads(done.stdout)
    except ValueError:
        raise RoleRefused(("role_sandbox_did_not_start",)) from None
    open_doors = sorted(name for name, kept in seen["kept_out"].items() if kept is not True)
    if open_doors or set(seen["kept_out"]) != set(ROLE_SANDBOX_CHECKS) or token in done.stdout:
        raise RoleRefused(tuple(f"role_sandbox_does_not_hold:{name}" for name in open_doors) or ("role_sandbox_incomplete",))
    return seen


# ------------------------------------------------------------------------------ stream
# Framework 0.33.0 (the user's instruction of 2026-11-29, PROJECT.md D82: "Keep the 128k safeguard limited to what the
# evidence supports ... Use only signals observable to the launcher at the time. A hit, elapsed time, or lack of a file write
# alone is insufficient grounds to stop. A saved portion of a deliverable or a new tool result can show progress. Treat
# missing telemetry as unknown. Consider a stop only at a retry boundary ... If the evidence is insufficient, log and warn
# under the existing allowance."). When one response of a session reaches the client's output limit, the client sends
# the session a message of its own and the model answers again: that message is the retry boundary. The launcher sees
# it in the stream it follows, and records for the stretch before it what it could see of progress. The replay of the
# earlier sessions (docs/agents/agent-b.md B-0132) found two sessions that ended without a hand-over after three such
# boundaries and two that recovered after a stretch in which nothing was seen: too few to stop a session on. So nothing
# is stopped here: each boundary is logged, and a stretch without anything seen is warned of.
RESPONSE_LIMIT_WORDS = "Output token limit hit."
SAVING_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
OUT_DIRECTORY = "/work/out"
RESPONSE_LIMIT_FILE = "response_limit.jsonl"


def limit_observations(stretches: Sequence[Mapping[str, Any]], out_changed: Sequence[bool | None] = ()) -> list[dict[str, Any]]:
    """What the launcher saw before each retry boundary of a session, in order. A fixed rule; nothing is stopped by it.

    A stretch is what the stream said between two boundaries (:attr:`SessionStream.stretches`); ``out_changed`` says,
    for the same stretches, whether the directory the session hands over from changed (None: not looked at, as in a
    replay). ``progress`` is ``seen`` when a tool result came back, a tool call saved a file below the hand-over
    directory, or that directory changed; ``unknown`` when the stream said nothing at all in the stretch (missing
    telemetry is not evidence of no progress); ``none_seen`` otherwise. ``without_progress_in_a_row`` counts the
    boundaries up to this one whose stretch was ``none_seen``. A hit by itself, the time, or the lack of a saved file
    by itself is no ground to stop, and this function names none.
    """
    told: list[dict[str, Any]] = []
    row = 0
    for index, stretch in enumerate(stretches):
        changed = out_changed[index] if index < len(out_changed) else None
        if stretch.get("tool_results", 0) > 0 or stretch.get("saves", 0) > 0 or changed is True:
            progress, row = "seen", 0
        elif stretch.get("events", 0) == 0:
            progress, row = "unknown", 0
        else:
            progress, row = "none_seen", row + 1
        told.append({"boundary": index + 1, **{key: stretch.get(key, 0) for key in ("events", "tool_results", "saves", "text_characters", "thinking_tokens_announced")}, "out_changed": changed, "progress": progress, "without_progress_in_a_row": row})
    return told


class SessionStream:
    """What the stream of one session has said so far."""

    @staticmethod
    def _stretch() -> dict[str, int]:
        return {"events": 0, "tool_results": 0, "saves": 0, "text_characters": 0, "thinking_tokens_announced": 0}

    def _note(self, kind: Any, event: Mapping[str, Any]) -> None:
        """Count what one event shows of the stretch since the last retry boundary, and close the stretch at a boundary."""
        message = event.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        blocks = [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []
        if kind == "user":
            if any(block.get("type") == "text" and str(block.get("text") or "").startswith(RESPONSE_LIMIT_WORDS) for block in blocks):
                self.limit_hits += 1
                self.stretches.append(self._open)
                self._open = self._stretch()
                return
            results = sum(1 for block in blocks if block.get("type") == "tool_result")
            self._open["tool_results"] += results
            self._open["events"] += 1
        elif kind == "assistant" and not (isinstance(message, dict) and message.get("model") == "<synthetic>"):
            self._open["events"] += 1
            for block in blocks:
                if block.get("type") == "tool_use" and block.get("name") in SAVING_TOOLS and OUT_DIRECTORY in str((block.get("input") or {}).get("file_path") or ""):
                    self._open["saves"] += 1
                elif block.get("type") == "text":
                    self._open["text_characters"] += len(str(block.get("text") or ""))
        elif kind == "system" and event.get("subtype") == "thinking_tokens":
            announced = event.get("estimated_tokens_delta")
            self._open["events"] += 1
            self._open["thinking_tokens_announced"] += announced if type(announced) is int and announced > 0 else 0

    def __init__(self) -> None:
        self.limit_hits = 0
        self.stretches: list[dict[str, int]] = []
        self._open = self._stretch()
        self.init: dict[str, Any] | None = None
        self.result: dict[str, Any] | None = None
        self.extra_usage = False
        self.lines = 0
        self.unreadable_lines = 0
        self._usage_by_message: dict[str, dict[str, int]] = {}
        self._uncounted_messages = 0
        self._thinking_announced = 0
        self._characters_shown = 0

    def feed(self, line: str) -> None:
        self.lines += 1
        try:
            event = json.loads(line)
        except ValueError:
            self.unreadable_lines += 1
            return
        if not isinstance(event, dict):
            self.unreadable_lines += 1
            return
        kind = event.get("type")
        self._note(kind, event)
        if kind == "system" and event.get("subtype") == "init" and self.init is None:
            self.init = event
        elif kind == "assistant":
            message = event.get("message")
            if isinstance(message, dict):
                # The blocks of one message arrive as several events with one id and one usage.
                try:
                    self._usage_by_message[str(message.get("id"))] = normal_usage(message.get("usage"))
                except UsageIncomplete:
                    self._uncounted_messages += 1
                self._characters_shown += _characters(message.get("content"))
        elif kind == "system" and event.get("subtype") == "thinking_tokens":
            announced = event.get("estimated_tokens_delta")
            if type(announced) is int and announced > 0:
                self._thinking_announced += announced
        elif kind == "result":
            self.result = event
        if _mentions_extra_usage(event):
            self.extra_usage = True

    @property
    def model(self) -> str | None:
        return None if self.init is None else self.init.get("model")

    @property
    def output_estimate(self) -> int:
        """Output tokens as far as the stream lets them be estimated: the thinking it announced
        and the text and tool inputs it showed, at :data:`CHARACTERS_PER_TOKEN` characters a token."""
        return self._thinking_announced + -(-self._characters_shown // CHARACTERS_PER_TOKEN)

    @property
    def stream_usage(self) -> dict[str, int] | None:
        """Usage added up over the messages seen so far; None when a message carried none.

        The events of the stream carry the output count of the start of their
        message, which leaves out nearly all of it (64 of 41,998 tokens for the
        actor of the rehearsal). The output is therefore the larger of that
        count and :attr:`output_estimate`. It is an estimate: the count that is
        charged is the one a session returns at its end.
        """
        if self._uncounted_messages or not self._usage_by_message:
            return None
        total = dict.fromkeys(("input_tokens", "cache_creation_input_tokens", "output_tokens", "cache_read_input_tokens"), 0)
        for usage in self._usage_by_message.values():
            for name, value in usage.items():
                total[name] += value
        total["output_tokens"] = max(total["output_tokens"], self.output_estimate)
        return total

    @property
    def stream_budget_tokens(self) -> int:
        usage = self.stream_usage
        return 0 if usage is None else budget_tokens(usage)

    def final_usage(self) -> tuple[dict[str, int] | None, bool]:
        """The usage to count and whether it is the one the session returned at its end."""
        if self.result is not None:
            for read, record in ((usage_of_models, self.result.get("modelUsage")), (normal_usage, self.result.get("usage"))):
                try:
                    return read(record), True
                except UsageIncomplete:
                    continue
        return self.stream_usage, False

    def models_used(self) -> tuple[str, ...]:
        per_model = None if self.result is None else self.result.get("modelUsage")
        if isinstance(per_model, dict) and per_model:
            return tuple(sorted(per_model))
        return () if self.model is None else (self.model,)


def _characters(content: Any) -> int:
    """The characters of text, thinking and tool input in the content blocks of one event."""
    if not isinstance(content, list):
        return 0
    total = 0
    for block in content:
        if not isinstance(block, dict):
            continue
        for name in ("text", "thinking"):
            if type(block.get(name)) is str:
                total += len(block[name])
        if block.get("type") == "tool_use":
            try:
                total += len(json.dumps(block.get("input")))
            except (TypeError, ValueError):
                pass
    return total


def _mentions_extra_usage(event: Mapping[str, Any]) -> bool:
    """True when an event says that paid usage beyond the subscription is being drawn on."""
    info = event.get("rate_limit_info")
    if not isinstance(info, Mapping):
        return False
    return info.get("rate_limit_type") == "overage" or info.get("isUsingOverage") is True


def same_model(requested: str, reported: Any) -> bool:
    """The reported model is the requested one, possibly with a date or a variant after it."""
    return type(reported) is str and (
        reported == requested or reported.startswith((requested + "-", requested + "["))
    )


def _words(text: Any, words: tuple[str, ...]) -> bool:
    return isinstance(text, str) and any(word in text.lower() for word in words)


def classify(stream: SessionStream, *, stopped: str | None, exit_code: int | None, log_text: str) -> str:
    """How the session ended, in the ledger's words."""
    if stopped is not None:
        return stopped
    result = stream.result
    told = "" if result is None else json.dumps([result.get("result"), result.get("errors"), result.get("api_error_status")])
    if _words(told, LIMIT_WORDS) or _words(log_text, LIMIT_WORDS):
        return "limit_reached"
    if _words(told, AUTH_WORDS) or _words(log_text, AUTH_WORDS) or (result or {}).get("api_error_status") in (401, 403):
        return "auth_failed"
    if result is None:
        return "failed_to_start" if stream.init is None else "error"
    if result.get("is_error") is not False or result.get("subtype") != "success" or exit_code != 0:
        return "error"
    return "ok"


# -------------------------------------------------------------------------- transcript
def take_transcript(home: RoleHome, session_id: str, directory: Path) -> Path | None:
    """Move the client's own transcript of a session from the configuration directory to the host.

    The client writes it below ``projects/`` of its configuration directory,
    which every role session shares; it is taken away so that no later session
    starts beside it, and kept because it records what was sent. None when the
    client wrote none. A link is never followed.
    """
    projects = home.projects
    if not projects.is_dir() or projects.is_symlink():
        return None
    for folder in sorted(projects.iterdir()):
        path = folder / f"{session_id}.jsonl"
        if folder.is_symlink() or path.is_symlink() or not path.is_file():
            continue
        target = directory / "client-transcript.jsonl"
        shutil.move(path, target)
        os.chmod(target, 0o600)
        return target
    return None


SIDE_FILES_DIR = "client-side-files"            # where the client's own folder of a session is kept on the host, beside its transcript
FOUND_BEFORE_DIR = "found-before-a-session"     # where what an earlier session left below ``projects/`` is kept, when a session finds it


def _entries(folder: Path) -> list[dict[str, Any]]:
    """What a folder holds, without following a link: each file with its size, each link with where it points."""
    found: list[dict[str, Any]] = []
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            found.append({"path": str(path.relative_to(folder)), "link_to": os.readlink(path)})
        elif path.is_file():
            found.append({"path": str(path.relative_to(folder)), "bytes": path.stat().st_size})
    return found


def _lock_down(path: Path) -> None:
    """A folder taken to the host is the host's alone: 0700 on every directory, 0600 on every file, no link followed."""
    for item in [path, *path.rglob("*")]:
        if item.is_symlink():
            continue
        os.chmod(item, 0o700 if item.is_dir() else 0o600)


def take_side_files(home: RoleHome, session_id: str, directory: Path) -> dict[str, Any] | None:
    """Move the client's own folder of a session from the configuration directory to the host, beside its transcript (framework 0.51.1).

    Beside ``projects/<folder>/<session id>.jsonl`` the client keeps a folder of the same name without the ending:
    the output of a tool that was too large for the conversation (``tool-results/``) and what it kept when a
    session summarized itself (``subagents/``). :func:`take_transcript` took the transcript and left that folder
    beside every later session of every role (found in the first GCP campaign, 2026-12-10/11: three sessions of the
    Curator left one). It is kept, because it holds what a session was shown, and it is kept on the host
    (``<directory>/client-side-files``). Returned: where it is kept and what it holds; None when the client left
    none. A link is never followed: a link under that name is removed as the link it is, and told.
    """
    projects = home.projects
    if not projects.is_dir() or projects.is_symlink():
        return None
    for folder in sorted(projects.iterdir()):
        path = folder / session_id
        if folder.is_symlink() or not (path.is_symlink() or path.is_dir()):
            continue
        if path.is_symlink():
            told = {"kept_at": None, "was_a_link_to": os.readlink(path), "files": []}
            path.unlink()
            return told
        target = directory / SIDE_FILES_DIR
        shutil.move(str(path), str(target))
        _lock_down(target)
        return {"kept_at": str(target), "files": _entries(target)}
    return None


def left_below_projects(home: RoleHome) -> list[str]:
    """What the configuration directory holds below ``projects/`` beside the empty folders of the client: the names a session would start beside. No link is followed."""
    projects = home.projects
    if not projects.is_dir() or projects.is_symlink():
        return []
    return sorted(str(path.relative_to(projects)) for folder in sorted(projects.iterdir()) if folder.is_dir() and not folder.is_symlink() for path in sorted(folder.iterdir()))


def sweep_projects(home: RoleHome, directory: Path) -> dict[str, Any] | None:
    """Move to the host whatever an earlier session left below ``projects/``, before a session starts (framework 0.51.1).

    A session that ended as the launcher expects leaves nothing there (:func:`take_transcript`,
    :func:`take_side_files`). A session that was killed, or a client that keeps a file under a name the launcher
    does not know, can: the next session of any role would start beside it. What is found is moved, as it is, to
    ``<directory>`` on the host and told; nothing is deleted and no link is followed (a link is moved as a link).
    None when nothing was there.
    """
    left = left_below_projects(home)
    if not left:
        return None
    projects = home.projects
    directory.mkdir(parents=True, mode=0o700)
    moved = []
    for name in left:
        target = directory / name.replace("/", "__")
        shutil.move(str(projects / name), str(target))
        if not target.is_symlink():
            _lock_down(target)
        moved.append(name)
    return {"kept_at": str(directory), "entries": moved}


class SessionsLock:
    """The lock of the configuration directory, held by a session while its client runs (framework 0.51.1).

    Every session holds it shared while its client runs. A session that can take it alone first (``alone``) knows
    that no client is writing below ``projects/``, and only then is what lies there moved (:func:`sweep_projects`):
    the transcript of a session that is still running is never taken from under it. After that it shares the lock
    (:meth:`share`). The lock is a file beside the configuration directory, on the host, which no sandbox binds.
    ``alone`` is None when the lock cannot be made: then nothing is known, and nothing is moved.
    """

    def __init__(self, home: RoleHome) -> None:
        self.alone: bool | None = None
        self._descriptor: int | None = None
        try:
            self._descriptor = os.open(home.config_dir.parent / f".{home.config_dir.name}.sessions-lock", os.O_RDWR | os.O_CREAT, 0o600)
        except OSError:
            return
        try:
            fcntl.flock(self._descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.alone = True
        except OSError:
            fcntl.flock(self._descriptor, fcntl.LOCK_SH)  # waits only while another session moves what it found
            self.alone = False

    def share(self) -> None:
        if self._descriptor is not None and self.alone:
            fcntl.flock(self._descriptor, fcntl.LOCK_SH)

    def close(self) -> None:
        if self._descriptor is not None:
            os.close(self._descriptor)
            self._descriptor = None


def requests_sent(transcript: Path) -> dict[str, Any] | None:
    """The models and efforts of the requests a transcript records; None when it records none.

    Read from the records of type ``api-request`` (client 2.1.323). The format
    is the client's own: what cannot be read is left out, never guessed.
    """
    if transcript.stat().st_size > TRANSCRIPT_BYTES:
        return None
    count, models, efforts, without_effort = 0, set(), set(), 0
    with open(transcript, encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if '"api-request"' not in line:
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            parameters = record.get("params") if isinstance(record, dict) and record.get("type") == "api-request" else None
            if not isinstance(parameters, dict):
                continue
            count += 1
            if type(parameters.get("model")) is str:
                models.add(parameters["model"])
            output = parameters.get("output_config")
            effort = output.get("effort") if isinstance(output, dict) else None
            if type(effort) is str:
                efforts.add(effort)
            else:
                without_effort += 1
    if count == 0:
        return None
    return {"requests": count, "models": sorted(models), "efforts": sorted(efforts), "without_effort": without_effort}


# ----------------------------------------------------------------------------- session
def run_role_session(
    request: RoleRequest,
    *,
    campaign: Mapping[str, Any],
    ledger: UsageLedger,
    home: RoleHome,
) -> RoleResult:
    """Run one session of one role; see the module documentation.

    :class:`RoleRefused` when the session was not started: the configuration
    is not the approved one, the role or a tool is not one of the campaign,
    the workspace is not a directory of its own, the configuration directory
    is not logged in with the subscription, or the ledger refuses.
    """
    validate_campaign(campaign)
    experiment = campaign["experiment"]
    reasons: list[str] = []
    if request.role not in experiment["roles"]:
        reasons.append(f"not_a_role_of_the_campaign:{request.role}")
    if not request.tools or any(tool not in FILE_TOOLS for tool in request.tools):
        reasons.append("only_file_tools_are_given_to_a_role")
    if not request.prompt.strip() or not request.system_prompt.strip():
        reasons.append("a_session_needs_a_prompt_and_a_system_prompt")
    workspace = Path(request.workspace)
    if not workspace.is_dir() or workspace.is_symlink():
        reasons.append("workspace_is_not_a_directory")
    if type(request.wall_clock_s) not in (int, float) or not request.wall_clock_s > 0:
        reasons.append("a_session_needs_a_wall_clock")
    if not reasons:
        reasons.extend(overlaps(home, workspace))
    if reasons:
        raise RoleRefused(tuple(reasons))
    version = client_version(home, workspace)
    require_subscription_login(home, workspace)
    # Framework 0.51.1: no session starts beside what an earlier one left below ``projects/``. It is moved to the host first; a
    # configuration directory it cannot be moved out of starts no session.
    lock = SessionsLock(home)
    try:
        return _run_role_session(request, campaign=campaign, ledger=ledger, home=home, workspace=workspace, version=version, lock=lock)
    finally:
        lock.close()


def _run_role_session(request: RoleRequest, *, campaign: Mapping[str, Any], ledger: UsageLedger, home: RoleHome, workspace: Path, version: str, lock: SessionsLock) -> RoleResult:
    """The session itself, under the lock of the configuration directory (:class:`SessionsLock`)."""
    experiment = campaign["experiment"]
    found_before: dict[str, Any] | None = None
    if lock.alone:
        try:
            found_before = sweep_projects(home, home.host_dir / "sessions" / FOUND_BEFORE_DIR / uuid.uuid4().hex)
        except OSError as error:
            raise RoleRefused((f"files_of_an_earlier_session_cannot_be_moved_out_of_the_configuration_directory:{type(error).__name__}",)) from error
        lock.share()
    elif left_below_projects(home):
        # Another session is running in this configuration directory, or the lock could not be made: what lies below ``projects/``
        # may be a running session's, and is left where it is. Told, so that the record of this session says what it started beside.
        found_before = {"kept_at": None, "not_moved": "another_session_is_running" if lock.alone is False else "no_lock", "entries": left_below_projects(home)}
    try:
        ledger_session = ledger.start_session(
            role=request.role,
            phase=request.phase,
            model=experiment["model"],
            effort=experiment["effort"],
            estimate_tokens=request.estimate_tokens,
            claude_code_version=version,
            diagnostic=request.diagnostic,
        )
    except LedgerRefusal as refusal:
        raise RoleRefused(tuple(f"ledger:{reason}" for reason in refusal.reasons)) from refusal

    session_id = str(uuid.uuid4())
    directory = home.host_dir / "sessions" / ledger_session
    directory.mkdir(parents=True, mode=0o700)
    boundaries: list[dict[str, Any]] = []
    stream_path = directory / "stream.jsonl"
    stream = SessionStream()
    stopped: str | None = None
    exit_code: int | None = None
    try:
        with open(stream_path, "xb") as kept, open(directory / "client.log", "xb") as log:
            process = subprocess.Popen(  # noqa: S603 - the command is built here
                sandbox_argv(home, workspace, client_argv(request, campaign, session_id, home), passwd=_passwd(home)),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=log,
                env={},
                start_new_session=True,
            )
            try:
                assert process.stdin is not None and process.stdout is not None
                process.stdin.write(request.prompt.encode("utf-8"))
                process.stdin.close()
                stopped = _follow(process, stream, kept, request, ledger, experiment["model"], at_a_boundary=_limit_observer(stream, workspace, directory / RESPONSE_LIMIT_FILE, boundaries))
            finally:
                if process.poll() is None:
                    process.kill()
                exit_code = process.wait()
        log_text = (directory / "client.log").read_text(encoding="utf-8", errors="replace")[-20_000:]
        status = classify(stream, stopped=stopped, exit_code=exit_code, log_text=log_text)
        usage, reconciled = stream.final_usage()
        transcript, sent = None, None
        try:
            transcript = take_transcript(home, session_id, directory)
            sent = None if transcript is None else requests_sent(transcript)
        except OSError:
            pass  # what the client kept could not be taken: the session is accounted for without it
        side_files: dict[str, Any] | None = None
        try:
            side_files = take_side_files(home, session_id, directory)
        except OSError as error:
            side_files = {"kept_at": None, "not_taken": type(error).__name__, "files": []}
        left_after = left_below_projects(home)
        if status == "ok" and sent is not None and any(effort != experiment["effort"] for effort in sent["efforts"]):
            status = "effort_mismatch"
    except BaseException:
        # Framework 0.51.1: a session that is interrupted leaves nothing of its client beside the next one either. The client is not running by now.
        with contextlib.suppress(OSError):
            take_transcript(home, session_id, directory)
        with contextlib.suppress(OSError):
            take_side_files(home, session_id, directory)
        ledger.end_session(ledger_session, status="error", usage=stream.stream_usage, reconciled=False, raw={"interrupted": True})
        raise
    result = stream.result or {}
    raw = {
        "session_id": session_id,
        "exit_code": exit_code,
        "stopped": stopped,
        **({"stop_margin_tokens": request.stop_margin_tokens} if request.stop_margin_tokens else {}),
        "client_version": version,
        "model_reported": stream.model,
        "effort_reported": None,  # the client's stream does not report the effort a session ran with
        "requests_sent": sent,  # from the client's transcript: models and efforts of the requests; None when not recorded
        "client_transcript": None if transcript is None else str(transcript),
        # Framework 0.51.1: the client's own folder of the session, taken with its transcript; what an earlier session had left and was
        # moved out before this one started; and what the configuration directory still holds below ``projects/`` now (nothing, as a rule).
        "client_side_files": side_files,
        "found_before_the_session": found_before,
        "left_below_projects": left_after,
        "output_estimate": stream.output_estimate,
        "models_used": list(stream.models_used()),
        "init": _init_summary(stream.init),
        "result": {key: result.get(key) for key in _RESULT_KEYS if key in result},
        "stream_usage": stream.stream_usage,
        "stream_lines": stream.lines,
        "unreadable_lines": stream.unreadable_lines,
        "stream_file": str(stream_path),
        **({"response_limit": {"hits": stream.limit_hits, "boundaries": boundaries, "acted_on": "nothing: logged and warned of under the existing allowance"}} if stream.limit_hits else {}),
    }
    ledger.end_session(ledger_session, status=status, usage=usage, reconciled=reconciled, raw=raw)
    return RoleResult(
        status=status,
        text=result.get("result") if isinstance(result.get("result"), str) else None,
        session_id=session_id,
        ledger_session=ledger_session,
        model_reported=stream.model,
        models_used=stream.models_used(),
        usage=usage,
        reconciled=reconciled,
        exit_code=exit_code,
        stream_path=stream_path,
        init=raw["init"],
        permission_denials=tuple(result.get("permission_denials") or ()),
        effort_sent=_one_effort(sent),
        requests_sent=sent,
        transcript_path=transcript,
    )


def _one_effort(sent: Mapping[str, Any] | None) -> str | None:
    """The effort of a session when every request that the transcript records carried the same one."""
    if sent is None or sent["without_effort"] or len(sent["efforts"]) != 1:
        return None
    return sent["efforts"][0]


_RESULT_KEYS = (
    "subtype",
    "is_error",
    "num_turns",
    "duration_ms",
    "duration_api_ms",
    "total_cost_usd",
    "usage",
    "modelUsage",
    "stop_reason",
    "api_error_status",
    "errors",
    "permission_denials",
)
_INIT_KEYS = (
    "model",
    "tools",
    "mcp_servers",
    "plugins",
    "slash_commands",
    "agents",
    "skills",
    "cwd",
    "permissionMode",
    "apiKeySource",
    "claude_code_version",
    "session_id",
)


def _init_summary(init: Mapping[str, Any] | None) -> dict[str, Any] | None:
    return None if init is None else {key: init.get(key) for key in _INIT_KEYS if key in init}


def _out_snapshot(workspace: Path) -> dict[str, tuple[int, int]] | None:
    """The files a session hands over from, by name, with size and time of change; None when the directory cannot be read."""
    try:
        return {str(path.relative_to(workspace / "out")): (path.stat().st_size, path.stat().st_mtime_ns) for path in sorted((workspace / "out").rglob("*")) if path.is_file()}
    except OSError:
        return None


def _limit_observer(stream: SessionStream, workspace: Path, file: Path, boundaries: list[dict[str, Any]]):
    """What the launcher does at a retry boundary: look at the hand-over directory, log what it saw, warn. It stops nothing."""
    seen = {"snapshot": _out_snapshot(workspace), "changed": []}

    def observe() -> None:
        now = _out_snapshot(workspace)
        seen["changed"].append(None if now is None or seen["snapshot"] is None else now != seen["snapshot"])
        seen["snapshot"] = now
        told = {"time": time.time(), **limit_observations(stream.stretches, seen["changed"])[-1], "stream_budget_tokens": stream.stream_budget_tokens}
        told["warning"] = (
            f"{told['without_progress_in_a_row']} stretch(es) in a row reached the limit of one response with nothing seen (no tool result, no file saved)"
            if told["progress"] == "none_seen" else None
        )
        boundaries.append(told)
        with open(file, "a", encoding="utf-8") as kept_log:
            kept_log.write(json.dumps(told, sort_keys=True) + "\n")
        sys.stderr.write(f"friday_agent.roles: response limit reached, boundary {told['boundary']}: progress {told['progress']}" + (f"; WARNING: {told['warning']}; the session goes on under its allowance" if told["warning"] else "") + "\n")

    return observe


def balance_text(*, allowance: int, charged: int, reserve: int) -> str:
    """The file a session reads to know what it has left (framework 0.57.0): counts of tokens, as the launcher has them from the session's own stream."""
    left = max(0, int(allowance) - int(charged))
    return "\n".join([
        "# What this session has been charged", "",
        "Kept by the host while the session runs, from the session's own stream, after each message. Counts of tokens; what a message",
        "writes is estimated until the session ends, so the numbers run a little behind.", "",
        f"- allowance of this session: {int(allowance):,}",
        f"- charged so far: {int(charged):,}",
        f"- left: {left:,}",
        f"- kept for writing the hand-over: {int(reserve):,}",
        f"- free for looking at earlier decisions again: {max(0, left - int(reserve)):,}", "",
    ])


def _keep_balance(request: RoleRequest, *, allowance: int, charged: int) -> None:
    """Write the file of the balance into the workspace, in one step; a file that cannot be written stops nothing."""
    if request.balance_file is None:
        return
    path = Path(request.workspace) / request.balance_file
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text(balance_text(allowance=allowance, charged=charged, reserve=request.balance_reserve_tokens), encoding="utf-8")
        os.chmod(temporary, 0o600)      # as every file of a workspace is closed when it is prepared
        temporary.replace(path)
    except OSError:
        with contextlib.suppress(OSError):
            temporary.unlink()


def _follow(
    process: subprocess.Popen,
    stream: SessionStream,
    kept: Any,
    request: RoleRequest,
    ledger: UsageLedger,
    model: str,
    at_a_boundary: Any = None,
) -> str | None:
    """Read the stream until it ends; return why the session was stopped by the host, if it was.

    ``at_a_boundary`` (framework 0.33.0) is called each time the stream shows that a response reached the client's
    output limit and the client asked the model to go on; what it logs changes nothing of when a session is stopped.
    """
    deadline = time.monotonic() + request.wall_clock_s
    # Framework 0.32.0: what this kind of session may still be charged (the working plan for formal work, the registered
    # allowance within the reserve for a diagnostic), never more than is left of the authorization.
    allowance_left = ledger.room_tokens(request.diagnostic)
    # Framework 0.57.0: what the session itself is told it has left is counted to the line at which it is stopped.
    told_allowance, told_charged = allowance_left - request.stop_margin_tokens, -1
    descriptor = process.stdout.fileno()
    os.set_blocking(descriptor, False)
    pending = b""
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return "timeout"
        readable, _, _ = select.select([descriptor], [], [], min(remaining, 1.0))
        if not readable:
            continue
        try:
            data = os.read(descriptor, 1 << 16)
        except BlockingIOError:
            continue
        if not data:
            if pending.strip():
                stream.feed(pending.decode("utf-8", errors="replace"))
            return None
        kept.write(data)
        kept.flush()
        pending += data
        *lines, pending = pending.split(b"\n")
        for line in lines:
            if not line.strip():
                continue
            hits = stream.limit_hits
            stream.feed(line.decode("utf-8", errors="replace"))
            if at_a_boundary is not None and stream.limit_hits > hits:
                at_a_boundary()
            if request.balance_file is not None and stream.stream_budget_tokens != told_charged:
                told_charged = stream.stream_budget_tokens
                _keep_balance(request, allowance=told_allowance, charged=told_charged)
            if stream.init is not None and not same_model(model, stream.model):
                return "model_mismatch"
            if stream.extra_usage:
                return "extra_usage"
            if stream.result is None and stream.stream_budget_tokens >= allowance_left:
                return "stopped_at_allowance"
            if stream.result is None and request.stop_margin_tokens and stream.stream_budget_tokens > allowance_left - request.stop_margin_tokens:
                return "stopped_before_allowance"  # less than the margin is left: stopped before the allowance is crossed
