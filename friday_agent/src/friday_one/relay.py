"""The MCP server of a role session: it runs inside the session's sandbox and forwards everything to the Host.

Started by the client, as the MCP configuration of a turn names it (:mod:`friday_one.sessions`)::

    /usr/bin/python3 -I /opt/friday/relay.py /run/friday/broker.sock [--keepalive-s SECONDS]

It knows no tool. ``tools/list`` asks the broker on the Host which tools this session has, and every ``tools/call``
is forwarded to the broker, whose content blocks are returned to the client unchanged; so tools are defined, decided
and recorded on the Host (:mod:`friday_one.toolserver`). It is the standard library alone and imports nothing of
``friday_one`` or ``friday_agent``: neither package is in the sandbox, this one file is bound there read-only. ``-I`` keeps the
working directory (the session's workspace, which the model writes) off ``sys.path``.

Towards the client: the MCP stdio transport, newline-delimited JSON-RPC 2.0 on standard input and output.
``initialize`` is answered at once, without asking the broker, so a server start never waits on the Host;
``ping`` with an empty result; notifications get no answer (``notifications/cancelled`` cancels the call it
names); an unknown method gets the JSON-RPC error -32601; a line that is not JSON, not an object or a batch gets
-32700 or -32600 and the server reads on -- no line ends it. A broker that cannot be reached, closes before it
answers, or answers with something that is not an answer, is told to the model as an ``isError`` result with a
sentence that says so; for ``tools/list`` it is a JSON-RPC error. When the client sent a ``progressToken`` with a
call, a ``notifications/progress`` goes out every ``--keepalive-s`` (20 s) while the call waits, and with every
progress line the broker sends, so the client's idle timer for the call is not reached.

Towards the broker (the wire, version 1, :mod:`friday_one.toolserver`): one unix-socket connection for each
request; the shim sends one JSON line and reads progress lines until one final JSON line. A cancelled call is
cancelled by closing its connection: the broker tells its handler.

Concurrency. Standard input is read by one thread and each ``tools/call`` is answered by a thread of its own, so
calls can be in flight together and their answers may come back in another order than they were asked. Chosen
because the stdio transport is multiplexed by request id: the MCP client may send a call before the last one is
answered, and a server that answered one call at a time could neither see a ``notifications/cancelled`` nor answer
a ``ping`` while a call of several minutes runs, and a call queued behind it would get no progress notification
while it waited. Whether client 2.1.341 sends concurrent calls on stdio was not observed (no live session was
run). What runs one at a time is decided on the Host: the broker runs the calls of a tool that is not declared
concurrent one after another.
"""

from __future__ import annotations

import json
import os
import select
import socket
import sys
import threading
import time
from typing import Any

PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")  # the newest first; only tools are offered, alike in all
SERVER_INFO = {"name": "friday-workbench", "version": "1.0"}
WIRE_VERSION = 1  # as friday_one.toolserver.WIRE_VERSION, which this file cannot import
KEEPALIVE_S = 20.0
CONNECT_TIMEOUT_S = 10.0
LIST_TIMEOUT_S = 25.0  # the client gives a server about 30 s to start; the list is part of it
MAX_LINE_BYTES = 16 * 1024 * 1024  # one message of the client
MAX_REPLY_BYTES = 256 * 1024 * 1024  # one answer of the broker; a result of several megabytes is far below it
MAX_CALLS_IN_FLIGHT = 32
READ_BYTES = 1 << 20

PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS, INTERNAL_ERROR = -32700, -32600, -32601, -32602, -32603


class BrokerUnreachable(Exception):
    """No connection to the broker could be made: nothing was asked of the Host."""


class BrokerFault(Exception):
    """The broker was asked, and what came back is not an answer."""


class Cancelled(Exception):
    """The client cancelled the call; it gets no answer."""


def _error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _failed(sentence: str) -> dict[str, Any]:
    """A tool result that tells the model that the call did not go through, and why."""
    return {"content": [{"type": "text", "text": sentence}], "isError": True}


def _key(request_id: Any) -> tuple[str, Any]:
    """In-flight calls by id: 1 and "1" are different ids."""
    return (type(request_id).__name__, request_id)


class _Call:
    """One call in flight: its connection to the broker, once made, and whether the client cancelled it."""

    def __init__(self) -> None:
        self.cancelled = threading.Event()
        self.connection: socket.socket | None = None
        self.lock = threading.Lock()

    def cancel(self) -> None:
        with self.lock:
            self.cancelled.set()
            if self.connection is not None:
                try:
                    self.connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass


class Shim:
    """The server: reads the client's messages from ``stdin`` and writes its answers to ``stdout`` (both binary)."""

    def __init__(self, socket_path: str, stdin: Any, stdout: Any, *, keepalive_s: float = KEEPALIVE_S) -> None:
        self.socket_path = socket_path
        self.keepalive_s = keepalive_s
        self._stdin = stdin
        self._stdout = stdout
        self._out = threading.Lock()
        self._calls: dict[tuple[str, Any], _Call] = {}
        self._calls_lock = threading.Lock()
        self.client_gone = False

    # ------------------------------------------------------------------ to the client
    def send(self, message: dict[str, Any]) -> None:
        data = (json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        with self._out:
            if self.client_gone:
                return
            try:
                self._stdout.write(data)
                self._stdout.flush()
            except (OSError, ValueError):
                self.client_gone = True  # the client closed its end: nothing more can be told

    def flush(self) -> None:
        with self._out:
            try:
                self._stdout.flush()
            except (OSError, ValueError):
                pass

    # ------------------------------------------------------------------ from the client
    def serve(self) -> None:
        """Read until the client closes standard input. No line ends it."""
        while not self.client_gone:
            line = self._stdin.readline(MAX_LINE_BYTES + 1)
            if not line:
                return
            if len(line) > MAX_LINE_BYTES and not line.endswith(b"\n"):
                while line and not line.endswith(b"\n"):  # the rest of the line is dropped with it
                    line = self._stdin.readline(MAX_LINE_BYTES + 1)
                self.send(_error(None, PARSE_ERROR, f"a message longer than {MAX_LINE_BYTES} bytes was not read"))
                if not line:
                    return
                continue
            try:
                self.handle(line)
            except Exception as error:  # noqa: BLE001 - the server outlives anything one message does to it
                self.send(_error(None, INTERNAL_ERROR, f"the workbench server could not handle a message: {type(error).__name__}"))

    def handle(self, line: bytes) -> None:
        text = line.strip()
        if not text:
            return
        try:
            message = json.loads(text)
        except ValueError:
            self.send(_error(None, PARSE_ERROR, "the line is not JSON"))
            return
        if isinstance(message, list):
            self.send(_error(None, INVALID_REQUEST, "a batch of messages is not taken; send them one by one"))
            return
        if not isinstance(message, dict):
            self.send(_error(None, INVALID_REQUEST, "a message is a JSON object"))
            return
        method, has_id, request_id = message.get("method"), "id" in message, message.get("id")
        if method is None and ("result" in message or "error" in message):
            return  # an answer to a request: this server sends none, so there is nothing it answers
        if has_id and (type(request_id) not in (int, str)):
            self.send(_error(None, INVALID_REQUEST, "the id of a request is a string or a whole number"))
            return
        if message.get("jsonrpc") != "2.0" or not isinstance(method, str):
            if has_id:
                self.send(_error(request_id, INVALID_REQUEST, "a request has jsonrpc \"2.0\" and a method"))
            return
        params = message.get("params", {})
        if params is None:
            params = {}
        if not has_id:
            if method == "notifications/cancelled" and isinstance(params, dict):
                self.cancel(params.get("requestId"))
            return  # notifications/initialized and every other notification: nothing to answer
        if not isinstance(params, dict):
            self.send(_error(request_id, INVALID_PARAMS, "params is an object"))
            return
        if method == "initialize":
            asked = params.get("protocolVersion")
            self.send({"jsonrpc": "2.0", "id": request_id, "result": {
                "protocolVersion": asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            }})
        elif method == "ping":
            self.send({"jsonrpc": "2.0", "id": request_id, "result": {}})
        elif method == "tools/list":
            threading.Thread(target=self._list, args=(request_id,), daemon=True).start()
        elif method == "tools/call":
            self._start_call(request_id, params)
        else:
            self.send(_error(request_id, METHOD_NOT_FOUND, f"the workbench server has no method {method!r}"))

    def cancel(self, request_id: Any) -> None:
        if type(request_id) not in (int, str):
            return
        with self._calls_lock:
            call = self._calls.get(_key(request_id))
        if call is not None:
            call.cancel()

    # ------------------------------------------------------------------ the two requests that go to the Host
    def _list(self, request_id: Any) -> None:
        try:
            reply = self.ask({"v": WIRE_VERSION, "op": "list"}, None, None, deadline=time.monotonic() + LIST_TIMEOUT_S)
            tools = reply.get("tools")
            if not isinstance(tools, list) or not all(isinstance(tool, dict) and isinstance(tool.get("name"), str) for tool in tools):
                raise BrokerFault(_told(reply, "answered the list of tools with no list of tools"))
        except BrokerUnreachable as error:
            self.send(_error(request_id, INTERNAL_ERROR, f"The Host's tool broker cannot be reached ({error}); no tool of the Host is available."))
            return
        except BrokerFault as error:
            self.send(_error(request_id, INTERNAL_ERROR, f"The Host's tool broker {error}; no tool of the Host is available."))
            return
        except Cancelled:
            return
        self.send({"jsonrpc": "2.0", "id": request_id, "result": {"tools": tools}})

    def _start_call(self, request_id: Any, params: dict[str, Any]) -> None:
        name, arguments = params.get("name"), params.get("arguments", {})
        meta = params.get("_meta")
        token = meta.get("progressToken") if isinstance(meta, dict) else None
        if type(token) not in (int, str):
            token = None
        if not isinstance(name, str) or not name:
            self.send(_error(request_id, INVALID_PARAMS, "tools/call names the tool"))
            return
        if arguments is None:
            arguments = {}
        call = _Call()
        with self._calls_lock:
            if _key(request_id) in self._calls:
                busy = "a call with this id is already in flight"
            elif len(self._calls) >= MAX_CALLS_IN_FLIGHT:
                busy = "full"
            else:
                busy = None
                self._calls[_key(request_id)] = call
        if busy == "full":
            self.send({"jsonrpc": "2.0", "id": request_id, "result": _failed(
                f"The tool {name!r} was not run: {MAX_CALLS_IN_FLIGHT} calls of the Host's tools are already in flight; wait for one of them to come back.")})
            return
        if busy is not None:
            self.send(_error(request_id, INVALID_REQUEST, busy))
            return
        threading.Thread(target=self._call, args=(request_id, name, arguments, token, call), daemon=True).start()

    def _call(self, request_id: Any, name: str, arguments: Any, token: Any, call: _Call) -> None:
        try:
            try:
                reply = self.ask({"v": WIRE_VERSION, "op": "call", "request": request_id, "tool": name, "arguments": arguments}, call, token)
                content, is_error = reply.get("content"), reply.get("isError", False)
                if not isinstance(content, list) or not all(isinstance(block, dict) and isinstance(block.get("type"), str) for block in content) or type(is_error) is not bool:
                    raise BrokerFault(_told(reply, "answered with something that is not a tool result"))
                result = {"content": content, "isError": is_error}
            except BrokerUnreachable as error:
                result = _failed(f"The Host's tool broker cannot be reached ({error}); the tool {name!r} was not run.")
            except BrokerFault as error:
                result = _failed(f"The Host's tool broker {error}; whether the tool {name!r} ran is not known.")
        except Cancelled:
            return  # a cancelled request is not answered
        finally:
            with self._calls_lock:
                self._calls.pop(_key(request_id), None)
        if call.cancelled.is_set():
            return
        self.send({"jsonrpc": "2.0", "id": request_id, "result": result})

    def ask(self, request: dict[str, Any], call: _Call | None, token: Any, *, deadline: float | None = None) -> dict[str, Any]:
        """Send one request to the broker and return its final line; progress lines on the way are told to the client."""
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            connection.settimeout(CONNECT_TIMEOUT_S)
            try:
                connection.connect(self.socket_path)
            except OSError as error:
                raise BrokerUnreachable(error.strerror or type(error).__name__) from None
            if call is not None:
                with call.lock:
                    if call.cancelled.is_set():
                        raise Cancelled
                    call.connection = connection
            try:
                connection.sendall((json.dumps(request, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
            except OSError as error:
                if call is not None and call.cancelled.is_set():
                    raise Cancelled from None
                raise BrokerFault(f"closed the connection before the request was sent ({error.strerror or type(error).__name__})") from None
            return self._read_reply(connection, call, token, deadline)
        finally:
            connection.close()

    def _read_reply(self, connection: socket.socket, call: _Call | None, token: Any, deadline: float | None) -> dict[str, Any]:
        pending = bytearray()
        searched = 0
        progress = 0
        told_at = time.monotonic()
        started = told_at
        while True:
            now = time.monotonic()
            waits = []
            if token is not None:
                waits.append(max(0.0, told_at + self.keepalive_s - now))
            if deadline is not None:
                if now >= deadline:
                    raise BrokerFault(f"did not answer within {LIST_TIMEOUT_S:.0f} s")
                waits.append(deadline - now)
            readable, _, _ = select.select([connection], [], [], min(waits) if waits else None)
            if call is not None and call.cancelled.is_set():
                raise Cancelled
            if not readable:
                if token is not None and time.monotonic() >= told_at + self.keepalive_s:
                    progress += 1
                    self.send(_progress(token, progress, f"waiting for the Host ({time.monotonic() - started:.0f} s)"))
                    told_at = time.monotonic()
                continue
            try:
                chunk = connection.recv(READ_BYTES)
            except OSError as error:
                if call is not None and call.cancelled.is_set():
                    raise Cancelled from None
                raise BrokerFault(f"broke the connection before it answered ({error.strerror or type(error).__name__})") from None
            if not chunk:
                if call is not None and call.cancelled.is_set():
                    raise Cancelled
                raise BrokerFault("closed the connection before it answered")
            pending += chunk
            if len(pending) > MAX_REPLY_BYTES:
                raise BrokerFault(f"answered with more than {MAX_REPLY_BYTES} bytes")
            while True:
                end = pending.find(b"\n", searched)
                if end < 0:
                    searched = len(pending)
                    break
                line = bytes(pending[:end])
                del pending[: end + 1]
                searched = 0
                try:
                    reply = json.loads(line)
                except ValueError:
                    raise BrokerFault("answered with a line that is not JSON") from None
                if not isinstance(reply, dict):
                    raise BrokerFault("answered with a line that is not an object")
                if set(reply) <= {"v", "progress"} and "progress" in reply:
                    if token is not None:
                        progress += 1
                        self.send(_progress(token, progress, str(reply["progress"])[:1000]))
                        told_at = time.monotonic()
                    continue
                if isinstance(reply.get("error"), str):
                    raise BrokerFault(f"refused the request: {reply['error']}")
                return reply


def _progress(token: Any, count: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "method": "notifications/progress", "params": {"progressToken": token, "progress": count, "message": message}}


def _told(reply: dict[str, Any], words: str) -> str:
    return words if not isinstance(reply.get("error"), str) else f"refused the request: {reply['error']}"


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 4) or (len(argv) == 4 and argv[2] != "--keepalive-s"):
        sys.stderr.write("usage: relay.py <socket> [--keepalive-s SECONDS]\n")
        return 2
    keepalive = KEEPALIVE_S
    if len(argv) == 4:
        try:
            keepalive = float(argv[3])
        except ValueError:
            keepalive = -1.0
        if not keepalive > 0:
            sys.stderr.write("--keepalive-s is a number of seconds above zero\n")
            return 2
    shim = Shim(argv[1], sys.stdin.buffer, sys.stdout.buffer, keepalive_s=keepalive)
    shim.serve()
    shim.flush()
    return 0


if __name__ == "__main__":
    code = main(sys.argv)
    sys.stderr.flush()
    # Calls still in flight run on threads of their own; the process ends without waiting for them or for the interpreter to
    # wind down around them. Their connections close with it, and the broker tells their handlers.
    os._exit(code)
