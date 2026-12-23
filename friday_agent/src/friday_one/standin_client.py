#!/usr/bin/python3 -I
"""A stand-in for the client (``claude``) that calls no model: for the tests of Friday 1.0 and its CPU walk.

It is installed as the binary of a client directory (:func:`install`) and started by :func:`friday_one.sessions.run_turn`
exactly as the real client would be, inside the same sandbox, with the same arguments. It speaks the client's
``stream-json`` on standard output, keeps a transcript below ``projects/`` of its configuration directory as the client
does, continues a conversation with ``--resume`` only when it finds that transcript, and starts the MCP server that
``--mcp-config`` names -- the real relay, which reaches the Host's real tool server -- and calls the Host's tools
through it. What it does in a turn is scripted. This file is the standard library alone: it runs inside the sandbox,
where neither ``friday_one`` nor ``friday_agent`` is.

The script
----------
``$CLAUDE_CONFIG_DIR/standin-script.json`` (:func:`write_script`): ``{"turns": [turn, ...]}``. The n-th process
started for a turn plays ``turns[n]`` (counted by the lines of ``standin-seen.jsonl`` beside it); past the last, it
plays the last again. A conversation played by the stand-in has no ``login-directory``: its configuration directory is
then the one the sandbox gives the client, and the script is found there. A turn::

    {"steps": [step, ...],     # in order; see below
     "exit": 0,                # the exit code, after the result line (default 0)
     "result": true,           # false: no result line, as a client that ends without one
     "stays": null,            # a name: after the result line, /work/<name> is made and the process waits to be stopped
     "session_id": null,       # "new": on --resume, the stream and transcript go on under a new id (as a fork)
     "folder": null,           # the folder below projects/ for a new transcript (default "-work", from the cwd)
     "find_in_any_folder": false,  # --resume finds the transcript in any folder, not only that of the cwd
     "usage": "per_process",   # "cumulative": the result's usage counts the earlier processes of the session too
     "model_usage": "session", # the result's modelUsage runs on over --resume, as client 2.1.341's does; "process": this process's only
     "model": null}            # the model the stream reports (default: the one --model asks for)

Steps::

    {"say": "text"}                              one assistant message with a text block
    {"call": "look", "arguments": {...}}         one assistant message calling mcp__<server>__look, then its result
    {"write": "notes.md", "text": "..."}         one assistant message using Write on /work/notes.md, then its result
    {"sleep": 2.5}                               wait, without a word on the stream
    {"wait_for": "go", "timeout_s": 30}          wait until /work/go exists
    {"until_stopped": true}                      wait for the Host's stop, however late it comes (the turn's own time is the bound)
    {"die": true}                                SIGKILL itself, there and then: a client that died mid-turn
    {"event": {...}}                             one line of the stream, as given
    {"rate_limit": {...}}                        a ``rate_limit_event`` with this ``rate_limit_info`` (see :func:`rate_limit_info`)
    {"record": {...}}                            one line of the transcript, as given
    {"compact": {...}}                           a request the stream does not show, of this usage (as the client's automatic
                                                 compaction): a ``compact_boundary`` line, counted in ``modelUsage`` only;
                                                ``"told"`` beside it: what that line says (``pre_tokens``, ``duration_ms``, ...)

With ``"replay": true`` beside ``turns`` (the CPU walk's kills), a process counts only the processes that ended (``standin-ended.jsonl``):
a turn whose process was killed with the Host is played again by the next process, which skips the ``call`` steps whose
results the killed one received (the call in flight when it was killed is made again) -- a role that goes on where its
turn was cut.

``say``, ``call`` and ``write`` take ``"usage": {...}`` for the usage of their message (default: 100 input, 20 cache
creation, 30 output, 1,000 cache read). Every message is preceded in the transcript by an ``api-request`` record with
the model and effort asked for, as the client 2.1.323 writes them.

Usage, as client 2.1.341 reports it (the first live campaign's ledger): the result's ``usage`` is this process's
messages; its ``modelUsage`` is this process's every request (``compact`` steps too) plus, on ``--resume``, the
``modelUsage`` of the last ``cost-state`` row of the transcript, which a process that ends (not one that is killed)
writes as its last line.

What it leaves for a test, beside the script: ``standin-seen.jsonl`` (one line per turn process, written as it starts:
argv, prompt, environment, the session and what it resumed) and ``standin-calls.jsonl`` (one line per tool call: the
tool, the result, the progress notifications seen). ``--version`` and ``auth status`` are answered as the client
answers them, logged in with the subscription, and are not counted as turns.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

VERSION = "0.0.0 (stand-in client)"
SCRIPT = "standin-script.json"
SEEN = "standin-seen.jsonl"
CALLS = "standin-calls.jsonl"
ENDED = "standin-ended.jsonl"
TOTALS = "standin-totals.json"
FOLDER = "-work"  # the client's folder for the working directory /work
FILE_TOOLS = ("Read", "Write", "Edit", "Glob", "Grep")
DEFAULT_USAGE = {"input_tokens": 100, "cache_creation_input_tokens": 20, "output_tokens": 30, "cache_read_input_tokens": 1000}
CAMEL = {"input_tokens": "inputTokens", "cache_creation_input_tokens": "cacheCreationInputTokens", "output_tokens": "outputTokens",
         "cache_read_input_tokens": "cacheReadInputTokens"}
PROTOCOL = "2025-11-25"
DISCOVER_ID = "server-discover-probe-1"  # what client 2.1.341 sends before initialize


# ------------------------------------------------------------------ on the Host: installing and scripting
def install(client_dir: Path | str) -> Path:
    """Make ``client_dir`` a client directory whose binary, ``bin/claude``, is this stand-in; returns the binary."""
    binary = Path(client_dir) / "bin" / "claude"
    binary.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__).resolve(), binary)
    os.chmod(binary, 0o755)
    return binary


def write_script(config_dir: Path | str, turns: list[dict[str, Any]]) -> Path:
    """Write the script the stand-in plays in the configuration directory of a conversation (see the module's documentation)."""
    path = Path(config_dir) / SCRIPT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"turns": list(turns)}, indent=1) + "\n", encoding="utf-8")
    return path


def seen(config_dir: Path | str) -> list[dict[str, Any]]:
    """What the turn processes of the stand-in were given, in order."""
    return _lines(Path(config_dir) / SEEN)


def calls(config_dir: Path | str) -> list[dict[str, Any]]:
    """The tool calls the stand-in made, in order, with what came back."""
    return _lines(Path(config_dir) / CALLS)


def _lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.is_file() else []


def rate_limit_info(*, seven_day: float | None = 0.5, five_hour: float | None = 0.2, status: str = "allowed", about: str = "seven_day",
                    rejected: str | None = None, overage: bool = False, resets_in_s: float = 3 * 24 * 3600, now: float | None = None) -> dict[str, Any]:
    """A ``rate_limit_info`` in the client's form (``usage.py`` shows a row): the windows given, each with a reset time
    ``resets_in_s`` from ``now``; ``rejected`` names a window that is used up; ``overage``: paid extra usage is drawn on."""
    at = time.time() if now is None else now
    windows = {}
    for kind, used in (("seven_day", seven_day), ("five_hour", five_hour)):
        if used is not None:
            own = "rejected" if kind == rejected else ("allowed_warning" if used >= 0.75 else "allowed")
            windows[kind] = {"utilization": used, "resetsAt": int(at + resets_in_s), "status": own}
    named = rejected or about
    top = windows.get(named, {})
    return {"status": "rejected" if rejected else status, "resetsAt": top.get("resetsAt"), "rateLimitType": "overage" if overage else named,
            "utilization": top.get("utilization"), "overageStatus": "allowed" if overage else "rejected",
            "overageDisabledReason": None if overage else "out_of_credits", "isUsingOverage": overage, "unifiedWindows": windows, "overageEnabled": overage}


# ------------------------------------------------------------------ in the sandbox: the client
class _Server:
    """The MCP server of ``--mcp-config``, as the client starts and asks it: one request at a time, newline-delimited JSON-RPC."""

    def __init__(self, name: str, spec: dict[str, Any]) -> None:
        self.name = name
        self.process = subprocess.Popen([spec["command"], *spec.get("args", [])], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.next_id = 0

    def send(self, message: dict[str, Any]) -> None:
        assert self.process.stdin is not None
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def ask(self, method: str, params: dict[str, Any], *, request_id: Any = None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """The answer to one request, and the notifications that came before it."""
        if request_id is None:
            self.next_id += 1
            request_id = self.next_id
        self.send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
        notes = []
        assert self.process.stdout is not None
        while True:
            line = self.process.stdout.readline()
            if not line:
                raise ConnectionError("the MCP server closed its output")
            message = json.loads(line)
            if message.get("id") == request_id and "method" not in message:
                return message, notes
            notes.append(message)

    def start(self) -> list[str]:
        """Discover, initialize and list, as client 2.1.341 does; the names of the tools."""
        self.ask("server/discover", {"_meta": {"protocolVersion": "2026-07-28"}}, request_id=DISCOVER_ID)
        answer, _ = self.ask("initialize", {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "stand-in", "version": VERSION}})
        if "result" not in answer:
            raise ConnectionError(f"initialize was refused: {answer}")
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        listed, _ = self.ask("tools/list", {})
        return [tool["name"] for tool in listed["result"]["tools"]]

    def close(self) -> None:
        if self.process.stdin is not None:
            self.process.stdin.close()
        try:
            self.process.wait(10)
        except subprocess.TimeoutExpired:
            self.process.kill()


class _Turn:
    def __init__(self, argv: list[str], config: Path, prompt: str) -> None:
        self.argv = argv
        self.config = config
        self.prompt = prompt
        script = json.loads((config / SCRIPT).read_text(encoding="utf-8"))
        turns = script["turns"]
        self.replay = bool(script.get("replay"))
        self.number = len(_lines(config / (ENDED if self.replay else SEEN)))
        self.turn: dict[str, Any] = turns[min(self.number, len(turns) - 1)] if turns else {"steps": []}
        # A turn played again after a kill: the calls the earlier process of the same turn was answered are not made again.
        self.answered = sum(1 for line in _lines(config / CALLS) if line.get("turn") == self.number) if self.replay else 0
        # ... nor the call in flight when it was killed, when the Host says it completed that call itself.
        self.completed = re.findall(r"The Host restarted during your call `([^`]+)`", prompt) if self.replay else []
        self.model = self.turn.get("model") or self.option("--model")
        self.effort = self.option("--effort")
        self.server: _Server | None = None
        self.tools: list[str] = []
        self.messages = 0
        self.usage = dict.fromkeys(DEFAULT_USAGE, 0)
        self.side = dict.fromkeys(DEFAULT_USAGE, 0)  # requests the stream does not show (compact steps)
        self.carried: dict[str, dict[str, int]] = {}  # the modelUsage restored on --resume
        self.last_text = ""

    def option(self, flag: str) -> str | None:
        return self.argv[self.argv.index(flag) + 1] if flag in self.argv else None

    # -------------------------------------------------------------- the session and its transcript
    def open_session(self) -> int:
        resumed = self.option("--resume")
        self.session = resumed or self.option("--session-id") or str(uuid.uuid4())
        projects = self.config / "projects"
        found = None
        if resumed:
            folders = sorted(projects.iterdir()) if self.turn.get("find_in_any_folder") and projects.is_dir() else [projects / FOLDER]
            found = next((folder / f"{resumed}.jsonl" for folder in folders if (folder / f"{resumed}.jsonl").is_file()), None)
        self._log(SEEN, {"turn": self.number, "argv": self.argv, "prompt": self.prompt, "environment": dict(os.environ),
                         "session_id": self.session, "resumed_from": None if found is None else str(found.relative_to(self.config))})
        if resumed and found is None:
            print(f"No conversation found with session ID: {resumed}", file=sys.stderr, flush=True)
            return 1
        if found is not None:
            self.transcript = found
            if self.turn.get("model_usage", "session") == "session":
                self.carried = _last_cost_state(found)
            if self.turn.get("session_id") == "new":
                self.session = str(uuid.uuid4())
                self.transcript = found.parent / f"{self.session}.jsonl"
                shutil.copyfile(found, self.transcript)
        else:
            self.transcript = projects / (self.turn.get("folder") or FOLDER) / f"{self.session}.jsonl"
            self.transcript.parent.mkdir(parents=True, exist_ok=True)
        self.record({"type": "user", "sessionId": self.session, "message": {"role": "user", "content": self.prompt}})
        return 0

    def record(self, record: dict[str, Any]) -> None:
        if "timestamp" not in record:  # as the client stamps each line of its transcript (UTC, ISO 8601)
            record = {**record, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + f".{int(time.time() * 1000) % 1000:03d}Z"}
        with open(self.transcript, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(record) + "\n")

    def emit(self, event: dict[str, Any]) -> None:
        print(json.dumps(event), flush=True)

    def _log(self, name: str, record: dict[str, Any]) -> None:
        with open(self.config / name, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(record) + "\n")

    # -------------------------------------------------------------- MCP
    def start_servers(self) -> list[dict[str, Any]]:
        given = self.option("--mcp-config")
        if given is None:
            return []
        (name, spec), = json.loads(Path(given).read_text(encoding="utf-8"))["mcpServers"].items()
        try:
            self.server = _Server(name, spec)
            self.tools = [f"mcp__{name}__{tool}" for tool in self.server.start()]
            return [{"name": name, "status": "connected"}]
        except (OSError, ValueError, KeyError, ConnectionError) as error:
            self.server = None
            return [{"name": name, "status": "failed", "error": str(error)}]

    def allowed(self, tool: str) -> bool:
        allowed = self.option("--allowedTools") or ""
        return any(tool == rule or (rule.endswith("*") and tool.startswith(rule[:-1])) for rule in allowed.replace(",", " ").split())

    # -------------------------------------------------------------- messages
    def message(self, content: list[dict[str, Any]], usage: dict[str, int] | None) -> None:
        self.messages += 1
        used = dict(DEFAULT_USAGE, **(usage or {}))
        for name, value in used.items():
            self.usage[name] += value
        self.record({"type": "api-request", "params": {"model": self.model, "output_config": {"effort": self.effort}}})
        message = {"id": f"msg_standin_{self.number}_{self.messages}", "type": "message", "role": "assistant", "model": self.model,
                   "content": content, "usage": used}
        self.record({"type": "assistant", "sessionId": self.session, "message": message})
        self.emit({"type": "assistant", "message": message, "session_id": self.session})

    def tool_result(self, use_id: str, content: Any, is_error: bool) -> None:
        block = {"type": "tool_result", "tool_use_id": use_id, "content": content, "is_error": is_error}
        self.record({"type": "user", "sessionId": self.session, "message": {"role": "user", "content": [block]}})
        self.emit({"type": "user", "message": {"role": "user", "content": [block]}, "session_id": self.session})

    def call(self, step: dict[str, Any]) -> None:
        name = f"mcp__{self.server.name if self.server else 'host'}__{step['call']}"
        use_id = f"toolu_standin_{self.number}_{self.messages + 1}"
        self.message([{"type": "tool_use", "id": use_id, "name": name, "input": step.get("arguments", {})}], step.get("usage"))
        progress: list[Any] = []
        if self.server is None or name not in self.tools:
            content, is_error = [{"type": "text", "text": f"No such tool available: {name}"}], True
        elif not self.allowed(name):
            content, is_error = [{"type": "text", "text": f"Permission to use {name} has been denied."}], True
        else:
            answer, notes = self.server.ask("tools/call", {"name": step["call"], "arguments": step.get("arguments", {}), "_meta": {"progressToken": use_id}})
            progress = [note.get("params", {}).get("message") for note in notes if note.get("method") == "notifications/progress"]
            if "result" in answer:
                content, is_error = answer["result"].get("content", []), bool(answer["result"].get("isError"))
            else:
                content, is_error = [{"type": "text", "text": f"MCP error: {answer.get('error')}"}], True
        self._log(CALLS, {"turn": self.number, "tool": step["call"], "arguments": step.get("arguments", {}), "content": content,
                          "is_error": is_error, "progress": progress})
        self.tool_result(use_id, content, is_error)

    def write(self, step: dict[str, Any]) -> None:
        path = Path("/work") / step["write"]
        use_id = f"toolu_standin_{self.number}_{self.messages + 1}"
        self.message([{"type": "tool_use", "id": use_id, "name": "Write", "input": {"file_path": str(path), "content": step.get("text", "")}}], step.get("usage"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(step.get("text", ""), encoding="utf-8")
        self.tool_result(use_id, f"File created successfully at: {path}", False)

    # -------------------------------------------------------------- the turn
    def play(self) -> int:
        if self.open_session():
            return 1
        servers = self.start_servers()
        tools = [tool for tool in (self.option("--tools") or "").split(",") if tool] + self.tools
        self.emit({"type": "system", "subtype": "init", "cwd": os.getcwd(), "session_id": self.session, "model": self.model, "tools": tools,
                   "mcp_servers": servers, "permissionMode": self.option("--permission-mode"), "apiKeySource": "none",
                   "claude_code_version": VERSION.split()[0]})
        started = time.monotonic()
        for step in self.turn.get("steps", []):
            if "say" in step:
                self.last_text = str(step["say"])
                self.message([{"type": "text", "text": self.last_text}], step.get("usage"))
            elif "call" in step:
                if self.answered > 0:
                    self.answered -= 1
                    continue
                if self.completed and step["call"] == self.completed[0]:
                    self.completed.pop(0)
                    continue
                self.call(step)
            elif "write" in step:
                self.write(step)
            elif "sleep" in step:
                time.sleep(float(step["sleep"]))
            elif "wait_for" in step:
                deadline = time.monotonic() + float(step.get("timeout_s", 30))
                while not (Path("/work") / step["wait_for"]).exists() and time.monotonic() < deadline:
                    time.sleep(0.05)
            elif step.get("until_stopped"):
                self.wait_to_be_stopped()
            elif step.get("die"):
                sys.stdout.flush()
                os.kill(os.getpid(), signal.SIGKILL)
            elif "event" in step:
                self.emit(step["event"])
            elif "rate_limit" in step:
                self.emit({"type": "rate_limit_event", "rate_limit_info": step["rate_limit"], "uuid": str(uuid.uuid4()), "session_id": self.session})
            elif "record" in step:
                self.record(step["record"])
            elif "compact" in step:
                for name in DEFAULT_USAGE:
                    self.side[name] += int(step["compact"].get(name, 0))
                self.emit({"type": "system", "subtype": "compact_boundary", "session_id": self.session, "uuid": str(uuid.uuid4()),
                           "compact_metadata": {"trigger": "auto", **(step.get("told") or {})}, "written_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        if self.server is not None:
            self.server.close()
        reported = self.reported_usage()
        model_usage = self.model_usage()
        self.record({"type": "cost-state", "sessionId": self.session, "modelUsage": model_usage})
        if self.turn.get("result", True):
            self.emit({"type": "result", "subtype": "success", "is_error": False, "result": self.last_text or "done", "session_id": self.session,
                       "num_turns": self.messages, "duration_ms": int((time.monotonic() - started) * 1000), "usage": reported,
                       "modelUsage": model_usage, "total_cost_usd": 0})
        if self.turn.get("stays"):
            (Path("/work") / self.turn["stays"]).touch()
            self.wait_to_be_stopped()
        if self.replay:
            self._log(ENDED, {"turn": self.number, "session_id": self.session})
        return int(self.turn.get("exit", 0))

    @staticmethod
    def wait_to_be_stopped() -> None:
        while True:
            signal.pause()

    def model_usage(self) -> dict[str, dict[str, int]]:
        """The ``modelUsage`` of the result and the ``cost-state``: what was restored, plus this process's every request."""
        told = {model: dict(values) for model, values in self.carried.items()}
        row = told.setdefault(self.model or "unknown", dict.fromkeys(CAMEL.values(), 0))
        for name, key in CAMEL.items():
            row[key] = int(row.get(key, 0)) + self.usage[name] + self.side[name]
        return told

    def reported_usage(self) -> dict[str, int]:
        """This process's usage, or with ``"usage": "cumulative"`` the session's since its first process."""
        path = self.config / TOTALS
        totals = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        before = totals.get(self.session, dict.fromkeys(DEFAULT_USAGE, 0))
        totals[self.session] = {name: before.get(name, 0) + self.usage[name] for name in DEFAULT_USAGE}
        path.write_text(json.dumps(totals), encoding="utf-8")
        return dict(totals[self.session]) if self.turn.get("usage") == "cumulative" else dict(self.usage)


def _last_cost_state(transcript: Path) -> dict[str, dict[str, int]]:
    told: dict[str, dict[str, int]] = {}
    for line in _lines(transcript):
        if line.get("type") == "cost-state" and isinstance(line.get("modelUsage"), dict):
            told = {str(model): {key: int(values.get(key, 0)) for key in CAMEL.values()} for model, values in line["modelUsage"].items()}
    return told


def main(argv: list[str]) -> int:
    if argv == ["--version"]:
        print(VERSION)
        return 0
    if argv == ["auth", "status"]:
        print(json.dumps({"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"}))
        return 0
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR", ""))
    if not (config / SCRIPT).is_file():
        print(f"the stand-in client has no script at {config / SCRIPT}", file=sys.stderr)
        return 2
    return _Turn(argv, config, sys.stdin.read()).play()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
