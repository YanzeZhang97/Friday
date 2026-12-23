"""The Host side of a session's workbench: the tools of one session, served on one unix socket, every call recorded.

The Host makes a :class:`ToolSet` for a session, registers on it the tools the session is given, and serves it with a
:class:`Broker` for as long as the session's client runs::

    tools = ToolSet(budgets={"rehearsals": 6})
    tools.register("probe", "What the camera sees now.", {"type": "object", "properties": {...}}, handler, quota=20)
    with Broker(tools, socket_dir, log_path):
        ...  # the session's client runs (friday_one.sessions.run_turn does all of this for a turn)

A handler is ``(arguments: dict, call: CallContext) -> str | list of content blocks``. Before it runs, the broker
checks the arguments against the schema's ``required`` and basic types (:func:`schema_problems`), the tool's quota
(at most so many calls in the session) and what the call would spend of the named budgets (a budget can be charged
by several tools and shared by several tool sets); a call that fails any of these is answered with an ``isError``
sentence and the handler is not called. A quota and a budget are spent when the handler is called, whatever it
returns: a run that failed has used what it used. A handler refuses a call with :class:`Refusal`, which can give the
call back (``spent=False``). Any other exception of a handler becomes an ``isError`` result that names its type and
message, without a traceback; the traceback goes to the Host's log and to the record of the call.

The record is an append-only JSONL file given by the Host. For each call: a line ``call_start`` when it is taken (so
a call that never ends is on record) and a line ``call`` when it ends, with its sequence number, tool, start and end
times and duration, the arguments (bounded, with the SHA-256 of their whole canonical JSON), the outcome (``ok``,
``error``, ``quota``, ``refused``), the kinds and sizes of the result blocks, what it charged, and the state of the
quota and budgets after it. A call that spent something has a line ``call_charged`` between the two, written before its
answer is sent, with that state: what a stopped Host counts again from. A list of the tools is recorded as ``list``, a request that is not one as ``malformed``, each before it is answered;
the ``call`` line is written before the call's connection is closed.
:meth:`Broker.counters` gives calls and seconds per tool.

The wire between the relay (:mod:`friday_one.relay`, called the shim below) and the broker, version 1. One unix-socket
connection for each request. The shim sends one line, a JSON object: ``{"v": 1, "op": "list"}`` or ``{"v": 1, "op":
"call", "request": <the client's id>, "tool": <name>, "arguments": {...}}``. The broker answers a call with zero or
more progress lines ``{"v": 1, "progress": <text>}`` and then one final line ``{"v": 1, "content": [...], "isError":
<bool>}``; a list with ``{"v": 1, "tools": [...]}``; a request it cannot take with ``{"v": 1, "error": <sentence>}``;
and closes the connection. A shim that closes its end before the final line cancels the call: the handler sees
``call.cancelled``, and its answer is dropped. Only a peer of the Host's own user is answered (``SO_PEERCRED``).

Threads: one accepting connections, one for each connection, and one watching each call's connection for a cancel.
Calls of tools declared ``concurrent`` run side by side; the calls of every other tool of the set run one at a time.
:meth:`Broker.stop` can be called while a call is in flight: the socket is removed at once, the call is cancelled
and its connection closed, and the handler's thread is given ``grace_s`` to end; one that runs on is recorded when it
ends, marked ``after_stop``.
"""

from __future__ import annotations

import base64
import copy
import dataclasses
import hashlib
import json
import logging
import os
import re
import select
import socket
import stat
import struct
import threading
import time
import traceback
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

LOG = logging.getLogger("friday_one.toolserver")
SOCKET_NAME = "broker.sock"  # in the directory of a session's channel, which holds it and nothing else
WIRE_VERSION = 1  # of the line protocol between the relay and the broker; the relay holds the same number
OUTCOMES = ("ok", "error", "quota", "refused")
TOOL_NAME = re.compile(r"^[A-Za-z0-9_-]{1,64}$")  # what MCP allows a tool's name to be
BUDGET_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
CONTENT_TYPES = ("text", "image", "audio", "resource", "resource_link")
MAX_REQUEST_BYTES = 8 * 1024 * 1024
MAX_REPLY_BYTES = 128 * 1024 * 1024
REQUEST_TIMEOUT_S = 30.0  # for the shim's one line; it sends it as soon as it is connected
SEND_TIMEOUT_S = 120.0
ARGUMENTS_RECORD_BYTES = 4096  # arguments up to this size are recorded whole; above it, an excerpt and the digest
MESSAGE_CHARACTERS = 2000  # of an exception's message, in the sentence the model is given
SOCKET_PATH_BYTES = 107  # what a unix socket's path can hold
CALL_RECORD_FIELDS = frozenset((  # the fields of a ``call`` line of the record, which a handler's note cannot replace
    "op", "seq", "tool", "request", "started", "ended", "duration_s", "arguments", "arguments_excerpt", "arguments_bytes",
    "arguments_sha256", "outcome", "is_error", "handler_called", "message", "error_type", "traceback", "result",
    "result_bytes", "charged", "state_after", "cancelled", "delivered", "after_stop",
))

_ACCOUNTS = threading.Lock()  # every quota and budget is counted under this one lock: a charge to several is all or nothing

Handler = Callable[[dict[str, Any], "CallContext"], Any]
Charge = Callable[[Mapping[str, Any]], Mapping[str, int]]


class Refusal(Exception):
    """Raised by a handler to refuse a call with a sentence for the model (outcome ``refused``).

    ``spent=False`` gives the call back: the quota and the budgets are as if it had not been made. Use it for a refusal
    that comes before any work, such as a name that names nothing.
    """

    def __init__(self, sentence: str, *, spent: bool = True) -> None:
        super().__init__(sentence)
        self.sentence = str(sentence)
        self.spent = bool(spent)


class Budget:
    """A named amount that calls spend from, such as the rehearsals of a cycle.

    Charged by the tools whose ``charge`` names it, and shared by every :class:`ToolSet` it is given to, so that several
    sessions can draw on one budget. Counted under one lock with every quota.

    ``limit``: a whole number, or a function without arguments that gives it, read at every check: what is allowed can
    grow while a session runs (the queries a revision adds, from the call after its verdict on). A function that fails
    leaves the limit it gave last.
    """

    def __init__(self, name: str, limit: int | Callable[[], int]) -> None:
        if not isinstance(name, str) or not BUDGET_NAME.match(name):
            raise ValueError("a budget is named by letters, digits, '_', '-' and '.', at most 64")
        self._limit_of = limit if callable(limit) else None
        self._limit = limit() if callable(limit) else limit
        if type(self._limit) is not int or self._limit < 0:
            raise ValueError("the limit of a budget is a whole number, zero or more")
        self.name = name
        self._spent = 0

    @property
    def limit(self) -> int:
        if self._limit_of is not None:
            try:
                told = self._limit_of()
            except Exception:  # noqa: BLE001 - the allowance could not be read now: what was allowed before stands
                LOG.exception("the limit of the budget %r could not be read", self.name)
            else:
                if type(told) is int and told >= 0:
                    self._limit = told
        return self._limit

    @property
    def spent(self) -> int:
        with _ACCOUNTS:
            return self._spent

    def state(self) -> dict[str, int]:
        """Limit, spent and left; the caller holds the lock of the accounts or reads a moment's view."""
        limit = self.limit
        return {"limit": limit, "spent": self._spent, "left": limit - self._spent}


@dataclasses.dataclass
class CallContext:
    """What a handler is told of its call, and how it can talk back while it runs."""

    seq: int
    tool: str
    request: Any  # the client's id of the request
    started: float  # time.time()
    cancelled: threading.Event  # set when the client cancels, the session's client is gone, or the broker stops
    _progress: Callable[[str], None] = dataclasses.field(repr=False, default=lambda message: None)
    notes: dict[str, Any] = dataclasses.field(default_factory=dict)  # added to the call's record line (see :meth:`note`)

    def progress(self, message: str) -> None:
        """Tell the client how the call is going; it is shown as the call's progress and keeps its idle timer from running out."""
        self._progress(str(message))

    def note(self, **fields: Any) -> None:
        """Fields for the record line of this call, written when it ends: what only the handler knows, such as the
        seconds it waited at the GPU gate (``gpu_wait_s``, which a turn leaves out of its wall clock,
        :mod:`friday_one.sessions`). A name of the record's own (:data:`CALL_RECORD_FIELDS`) or a value JSON cannot
        write is refused at once (ValueError), so that a handler's mistake shows where it is made; a name noted again
        is replaced."""
        for name, value in fields.items():
            if name in CALL_RECORD_FIELDS:
                raise ValueError(f"{name!r} is a field of the call's record and cannot be noted")
            try:
                json.dumps(value, allow_nan=False)
            except (TypeError, ValueError) as error:
                raise ValueError(f"the note {name!r} is not a JSON value: {error}") from None
            self.notes[name] = copy.deepcopy(value)


@dataclasses.dataclass(frozen=True)
class Tool:
    """One tool of a session, as registered."""

    name: str
    description: str
    input_schema: Mapping[str, Any]
    handler: Handler
    quota: int | None = None  # at most this many calls of it in the session; None: no limit of its own
    charge: Charge | None = None  # arguments -> what one call spends of which named budgets
    concurrent: bool = False  # False: its calls run one at a time with those of every other tool that is not concurrent
    annotations: Mapping[str, Any] | None = None  # MCP's hints to the client (readOnlyHint, ...), passed on as they are

    def describe(self) -> dict[str, Any]:
        described = {"name": self.name, "description": self.description, "inputSchema": copy.deepcopy(dict(self.input_schema))}
        if self.annotations:
            described["annotations"] = copy.deepcopy(dict(self.annotations))
        return described


@dataclasses.dataclass(frozen=True)
class Outcome:
    """How one call ended, as :meth:`ToolSet.run` tells it."""

    kind: str  # one of OUTCOMES
    content: list[dict[str, Any]]
    message: str | None = None  # the sentence the model was given, for every outcome but ok
    error_type: str | None = None
    traceback: str | None = None  # Host only
    handler_called: bool = False
    charged: Mapping[str, int] = dataclasses.field(default_factory=dict)

    @property
    def is_error(self) -> bool:
        return self.kind != "ok"


def text_block(text: str) -> dict[str, Any]:
    return {"type": "text", "text": str(text)}


def image_block(data: bytes, mime_type: str = "image/png") -> dict[str, Any]:
    """An image for the model, from the bytes of the file."""
    return {"type": "image", "data": base64.b64encode(bytes(data)).decode("ascii"), "mimeType": mime_type}


def _sentence(kind: str, text: str, **fields: Any) -> Outcome:
    return Outcome(kind=kind, content=[text_block(text)], message=text, **fields)


# ------------------------------------------------------------------------------ input
_TYPES: dict[str, Callable[[Any], bool]] = {
    "string": lambda value: isinstance(value, str),
    "integer": lambda value: (type(value) is int) or (type(value) is float and value.is_integer()),
    "number": lambda value: type(value) in (int, float),
    "boolean": lambda value: type(value) is bool,
    "array": lambda value: isinstance(value, list),
    "object": lambda value: isinstance(value, dict),
    "null": lambda value: value is None,
}


def _kind(value: Any) -> str:
    for name in ("boolean", "integer", "number", "string", "array", "object", "null"):
        if _TYPES[name](value):
            return name
    return type(value).__name__


def schema_problems(value: Any, schema: Any, where: str = "arguments") -> list[str]:
    """What keeps ``value`` from matching ``schema``, in words; empty when nothing does.

    A deliberate subset of JSON Schema, with no dependency: ``type`` (one or a list), ``enum``, ``required``,
    ``properties``, ``additionalProperties`` (false or a schema) and ``items``, at any depth. Anything else of a schema
    is not checked here; a handler checks what it needs beyond it.
    """
    if not isinstance(schema, Mapping):
        return []
    kinds = schema.get("type")
    if kinds is not None:
        names = [kinds] if isinstance(kinds, str) else [name for name in kinds if isinstance(name, str)]
        if names and not any(_TYPES.get(name, lambda value: True)(value) for name in names):
            return [f"{where} should be {' or '.join(names)}, not {_kind(value)}"]
    problems: list[str] = []
    if isinstance(schema.get("enum"), list) and not any(value == choice and type(value) is type(choice) for choice in schema["enum"]):
        problems.append(f"{where} should be one of {json.dumps(schema['enum'])[:200]}")
    if isinstance(value, dict):
        for name in schema.get("required") or ():
            if name not in value:
                problems.append(f"{where} lacks {name!r}, which is required")
        properties = schema.get("properties") if isinstance(schema.get("properties"), Mapping) else {}
        others = schema.get("additionalProperties", True)
        for name, item in value.items():
            if name in properties:
                problems.extend(schema_problems(item, properties[name], f"{where}.{name}"))
            elif others is False:
                problems.append(f"{where} has {name!r}, which the tool does not take")
            elif isinstance(others, Mapping):
                problems.extend(schema_problems(item, others, f"{where}.{name}"))
    if isinstance(value, list) and isinstance(schema.get("items"), Mapping):
        for index, item in enumerate(value):
            problems.extend(schema_problems(item, schema["items"], f"{where}[{index}]"))
    return problems


def content_blocks(result: Any) -> list[dict[str, Any]]:
    """What a handler returned, as MCP content blocks; ValueError when it is not one.

    A string is one text block; a list holds blocks (a string in it is a text block). A block is passed on as it is
    once it has the fields of its type. Any other JSON value -- a dict, a number, a list that is not of blocks -- is one
    text block of its compact JSON, so that a tool need not wrap a structured answer itself; a single block is
    therefore given in a list (``[image_block(...)]``), since a dict alone is data. A list is of blocks when every item
    is a string or a mapping whose ``type`` is one of MCP's (:data:`CONTENT_TYPES`). ``None`` stays an error: a
    handler that returns nothing has most likely forgotten to, and the model is not told ``null`` as if it were an
    answer. A value JSON cannot write (an object, ``NaN``) is an error too.
    """
    if isinstance(result, str):
        return [text_block(result)]
    if result is None:
        raise ValueError("the handler returned None")
    if not (isinstance(result, (list, tuple)) and all(isinstance(block, str) or (isinstance(block, Mapping) and block.get("type") in CONTENT_TYPES) for block in result)):
        try:
            return [text_block(json.dumps(result, separators=(",", ":"), ensure_ascii=False, allow_nan=False))]
        except (TypeError, ValueError) as error:
            raise ValueError(f"a handler returns text, content blocks or a JSON value; this {type(result).__name__} is none of them: {error}") from None
    blocks = []
    for index, block in enumerate(result):
        if isinstance(block, str):
            blocks.append(text_block(block))
            continue
        if not isinstance(block, Mapping) or not isinstance(block.get("type"), str):
            raise ValueError(f"block {index} is not a content block: {type(block).__name__}")
        kind = block["type"]
        if kind not in CONTENT_TYPES:
            raise ValueError(f"block {index} is of a type MCP does not have: {kind!r}")
        if kind == "text" and not isinstance(block.get("text"), str):
            raise ValueError(f"text block {index} has no text")
        if kind in ("image", "audio") and not (isinstance(block.get("data"), str) and isinstance(block.get("mimeType"), str)):
            raise ValueError(f"{kind} block {index} needs base64 data and a mimeType")
        blocks.append(dict(block))
    return blocks


# ------------------------------------------------------------------------------ tools
class ToolSet:
    """The tools of one session and what they have used: a new set for each session.

    Budgets are given by name and limit, or as :class:`Budget` objects that other sets share.
    """

    def __init__(self, budgets: Iterable[Budget] | Mapping[str, int] = ()) -> None:
        given = [Budget(name, limit) for name, limit in budgets.items()] if isinstance(budgets, Mapping) else list(budgets)
        self.budgets: dict[str, Budget] = {}
        for budget in given:
            if not isinstance(budget, Budget) or budget.name in self.budgets:
                raise ValueError("budgets are Budget objects with names of their own")
            self.budgets[budget.name] = budget
        self._tools: dict[str, Tool] = {}
        self._used: dict[str, int] = {}
        self._one_at_a_time = threading.Lock()
        self._registry = threading.Lock()

    def register(
        self,
        name: str,
        description: str,
        input_schema: Mapping[str, Any],
        handler: Handler,
        *,
        quota: int | None = None,
        charge: Charge | None = None,
        concurrent: bool = False,
        annotations: Mapping[str, Any] | None = None,
    ) -> Tool:
        if not isinstance(name, str) or not TOOL_NAME.match(name):
            raise ValueError("a tool is named by 1 to 64 letters, digits, '_' and '-'")
        if not isinstance(description, str) or not description.strip():
            raise ValueError(f"the tool {name!r} needs a description: it is what the model reads")
        if not isinstance(input_schema, Mapping) or input_schema.get("type") != "object":
            raise ValueError(f"the input schema of {name!r} is an object schema ({{\"type\": \"object\", ...}})")
        try:
            json.dumps(input_schema)
            json.dumps(annotations)
        except (TypeError, ValueError) as error:
            raise ValueError(f"the schema and annotations of {name!r} are JSON: {error}") from None
        if not callable(handler) or (charge is not None and not callable(charge)):
            raise ValueError(f"the handler and the charge of {name!r} are functions")
        if quota is not None and (type(quota) is not int or quota < 0):
            raise ValueError(f"the quota of {name!r} is a whole number of calls, zero or more")
        tool = Tool(name, description, dict(input_schema), handler, quota, charge, bool(concurrent), None if annotations is None else dict(annotations))
        with self._registry:
            if name in self._tools:
                raise ValueError(f"a tool {name!r} is already registered")
            self._tools[name] = tool
            self._used[name] = 0
        return tool

    @property
    def names(self) -> tuple[str, ...]:
        with self._registry:
            return tuple(self._tools)

    def tool(self, name: str) -> Tool | None:
        with self._registry:
            return self._tools.get(name)

    def describe(self) -> list[dict[str, Any]]:
        with self._registry:
            return [tool.describe() for tool in self._tools.values()]

    def state(self, name: str | None = None) -> dict[str, Any]:
        """The budgets of the set and, for ``name``, its quota: limit, used, left."""
        tool = None if name is None else self.tool(name)
        with _ACCOUNTS:
            budgets = {key: budget.state() for key, budget in sorted(self.budgets.items())}
            quota = None
            if tool is not None and tool.quota is not None:
                quota = {"limit": tool.quota, "used": self._used[tool.name], "left": tool.quota - self._used[tool.name]}
        return {"budgets": budgets, "quota": quota}

    def accounts(self) -> dict[str, Any]:
        """Everything the set has counted: each budget's limit, spent and left, and each quota's limit, used and left.

        What a conversation keeps between its turns (``quota.json``, :mod:`friday_one.sessions`), so that a set made
        anew for a later turn, or after the Host was restarted, goes on from it (:meth:`load_accounts`).
        """
        with _ACCOUNTS:
            return {
                "budgets": {key: budget.state() for key, budget in sorted(self.budgets.items())},
                "quotas": {name: {"limit": tool.quota, "used": self._used[name], "left": tool.quota - self._used[name]}
                           for name, tool in sorted(self._tools.items()) if tool.quota is not None},
            }

    def load_accounts(self, accounts: Mapping[str, Any]) -> None:
        """Go on from what :meth:`accounts` gave: each budget and quota of this set that it names is set to what was
        spent or used then. A limit is this set's own, never the one written; a name this set does not have is left
        out. ValueError, and nothing set, when a count is not a whole number of zero or more."""
        budgets = accounts.get("budgets") or {}
        quotas = accounts.get("quotas") or {}
        spent = {name: told.get("spent") for name, told in budgets.items() if name in self.budgets and isinstance(told, Mapping)}
        used = {name: told.get("used") for name, told in quotas.items() if name in self._used and isinstance(told, Mapping)}
        if any(type(count) is not int or count < 0 for count in (*spent.values(), *used.values())):
            raise ValueError("what was spent or used is a whole number, zero or more")
        with _ACCOUNTS:
            for name, count in spent.items():
                self.budgets[name]._spent = count
            for name, count in used.items():
                self._used[name] = count

    def _charges(self, tool: Tool, arguments: dict[str, Any]) -> dict[str, int]:
        asked = tool.charge(copy.deepcopy(arguments)) if tool.charge is not None else {}
        if not isinstance(asked, Mapping):
            raise TypeError(f"the charge of {tool.name!r} returned {type(asked).__name__}, not a mapping of budget names to amounts")
        charges = {}
        for budget, amount in asked.items():
            if budget not in self.budgets:
                raise KeyError(f"the charge of {tool.name!r} names the budget {budget!r}, which this set does not have")
            if type(amount) is not int or amount < 0:
                raise ValueError(f"the charge of {tool.name!r} to {budget!r} is not a whole number, zero or more: {amount!r}")
            if amount:
                charges[budget] = amount
        return charges

    def _give_back(self, tool: Tool, charges: Mapping[str, int]) -> None:
        with _ACCOUNTS:
            self._used[tool.name] -= 1
            for budget, amount in charges.items():
                self.budgets[budget]._spent -= amount

    def run(self, name: str, arguments: Any, call: CallContext) -> Outcome:
        """One call, from the checks to the handler's result. Never raises for what a tool or the arguments do."""
        tool = self.tool(name) if isinstance(name, str) else None
        if tool is None:
            known = ", ".join(sorted(self.names)) or "none"
            return _sentence("refused", f"There is no tool {str(name)[:100]!r} in this session; its tools are: {known}.")
        if not isinstance(arguments, dict):
            return _sentence("refused", f"The arguments of a call are a JSON object, not {_kind(arguments)}; the tool {name!r} was not run.")
        problems = schema_problems(arguments, tool.input_schema)
        if problems:
            told = "; ".join(problems[:5]) + (f"; and {len(problems) - 5} more" if len(problems) > 5 else "")
            return _sentence("refused", f"The arguments do not match the input schema of {name!r}: {told}. The tool was not run.")
        try:
            charges = self._charges(tool, arguments)
        except Exception as error:  # noqa: BLE001 - a fault of the Host's charge function, told and recorded
            return _sentence("error", f"The tool {name!r} could not be charged and was not run: {type(error).__name__}: {str(error)[:MESSAGE_CHARACTERS]}",
                             error_type=type(error).__name__, traceback=traceback.format_exc())
        holding = False
        if not tool.concurrent:
            while not self._one_at_a_time.acquire(timeout=0.25):
                if call.cancelled.is_set():
                    return _sentence("refused", f"The call of {name!r} was cancelled before it ran.")
            holding = True
        try:
            if call.cancelled.is_set():
                return _sentence("refused", f"The call of {name!r} was cancelled before it ran.")
            with _ACCOUNTS:
                if tool.quota is not None and self._used[name] >= tool.quota:
                    return _sentence("quota", f"The tool {name!r} may be called {tool.quota} time(s) in this session and all of them have been used; it was not run.")
                for budget, amount in sorted(charges.items()):
                    limit = self.budgets[budget].limit
                    left = limit - self.budgets[budget]._spent
                    if amount > left:
                        return _sentence("quota", f"This call of {name!r} would spend {amount} of the budget {budget!r}, which has {left} of {limit} left; it was not run.")
                self._used[name] += 1
                for budget, amount in charges.items():
                    self.budgets[budget]._spent += amount
            try:
                result = tool.handler(copy.deepcopy(arguments), call)
            except Refusal as refusal:
                if not refusal.spent:
                    self._give_back(tool, charges)
                return _sentence("refused", refusal.sentence, handler_called=True, charged=charges if refusal.spent else {})
            except Exception as error:  # noqa: BLE001 - a tool's failure is the model's to read and the Host's to record
                text = f"The tool {name!r} failed: {type(error).__name__}: {str(error)[:MESSAGE_CHARACTERS]}"
                LOG.error("workbench tool %r failed (call %s)", name, call.seq, exc_info=True)
                return _sentence("error", text, error_type=type(error).__name__, traceback=traceback.format_exc(), handler_called=True, charged=charges)
            try:
                content = content_blocks(result)
            except ValueError as error:
                LOG.error("workbench tool %r returned no result (call %s): %s", name, call.seq, error)
                return _sentence("error", f"The tool {name!r} returned nothing the client can be given; the Host has recorded why.",
                                 error_type="InvalidResult", traceback=str(error), handler_called=True, charged=charges)
            return Outcome(kind="ok", content=content, handler_called=True, charged=charges)
        finally:
            if holding:
                self._one_at_a_time.release()


# ------------------------------------------------------------------------------ broker
def _encode(message: Mapping[str, Any]) -> bytes:
    return (json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=repr)


def arguments_record(arguments: Any) -> dict[str, Any]:
    """The arguments as the record keeps them: whole up to :data:`ARGUMENTS_RECORD_BYTES`, else an excerpt; always the digest of the whole."""
    text = _canonical(arguments)
    data = text.encode("utf-8")
    kept: dict[str, Any] = {"arguments_bytes": len(data), "arguments_sha256": hashlib.sha256(data).hexdigest()}
    if len(data) <= ARGUMENTS_RECORD_BYTES:
        kept["arguments"] = arguments
    else:
        kept["arguments"] = None
        kept["arguments_excerpt"] = data[:ARGUMENTS_RECORD_BYTES].decode("utf-8", errors="ignore")
    return kept


def result_record(content: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Kind and size of each block of a result: the text's bytes, the base64 characters of an image."""
    kept = []
    for block in content:
        told: dict[str, Any] = {"type": block.get("type")}
        if isinstance(block.get("text"), str):
            told["bytes"] = len(block["text"].encode("utf-8"))
        elif isinstance(block.get("data"), str):
            told["bytes"] = len(block["data"])
            told["mimeType"] = block.get("mimeType")
        else:
            told["bytes"] = len(_canonical(block).encode("utf-8"))
        kept.append(told)
    return kept


def _bounded(value: Any) -> Any:
    return value if not isinstance(value, str) or len(value) <= 200 else value[:200]


def _peer_uid(connection: socket.socket) -> int | None:
    try:
        credentials = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
    except (OSError, AttributeError):
        return None
    return struct.unpack("3i", credentials)[1]


class _BadRequest(Exception):
    pass


@dataclasses.dataclass
class _Flight:
    connection: socket.socket
    cancelled: threading.Event = dataclasses.field(default_factory=threading.Event)
    done: threading.Event = dataclasses.field(default_factory=threading.Event)
    sending: threading.Lock = dataclasses.field(default_factory=threading.Lock)


class Broker:
    """Serves one :class:`ToolSet` on ``<socket_dir>/broker.sock`` and records every call in ``log_path``.

    A context manager: the socket is there between :meth:`start` and :meth:`stop`, and only then.
    """

    def __init__(self, tools: ToolSet, socket_dir: Path | str, log_path: Path | str, *, grace_s: float = 5.0) -> None:
        self.tools = tools
        self.socket_dir = Path(socket_dir)
        self.socket_path = self.socket_dir / SOCKET_NAME
        self.log_path = Path(log_path)
        self.grace_s = grace_s
        if len(str(self.socket_path).encode()) > SOCKET_PATH_BYTES:
            raise ValueError(f"the socket's path is longer than a unix socket's {SOCKET_PATH_BYTES} bytes: {self.socket_path}")
        self._lock = threading.Lock()
        self._log_lock = threading.Lock()
        self._seq = 0
        self._lists = 0
        self._flights: dict[int, _Flight] = {}
        self._threads: set[threading.Thread] = set()
        self._counters: dict[str, dict[str, float]] = {}
        self._listener: socket.socket | None = None
        self._accepting: threading.Thread | None = None
        self._stopping = threading.Event()
        self._bound: tuple[int, int] | None = None

    # ------------------------------------------------------------------ life
    def __enter__(self) -> Broker:
        return self.start()

    def __exit__(self, *exc: Any) -> None:
        self.stop()

    def start(self) -> Broker:
        if self._listener is not None or self._stopping.is_set():
            raise RuntimeError("a broker is started once")
        if self.socket_dir.is_symlink():
            raise ValueError(f"the directory of the socket is a link: {self.socket_dir}")
        self.socket_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        if os.path.lexists(self.socket_path):
            if not stat.S_ISSOCK(os.lstat(self.socket_path).st_mode):
                raise FileExistsError(f"{self.socket_path} is there and is not a socket")
            probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            probe.settimeout(1.0)
            try:
                probe.connect(str(self.socket_path))
            except OSError:
                os.unlink(self.socket_path)  # a socket that no one serves: left by a broker that did not stop
            else:
                raise FileExistsError(f"another broker serves {self.socket_path}")
            finally:
                probe.close()
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            listener.bind(str(self.socket_path))
            os.chmod(self.socket_path, 0o600)
            made = os.stat(self.socket_path)
            listener.listen(64)
            listener.settimeout(0.25)
        except BaseException:
            listener.close()
            raise
        self._bound = (made.st_dev, made.st_ino)
        self._listener = listener
        self._accepting = threading.Thread(target=self._accept, name=f"workbench-accept-{self.socket_dir.name}", daemon=True)
        self._accepting.start()
        return self

    def stop(self) -> None:
        """Stop serving: the socket goes at once; calls in flight are cancelled and given ``grace_s`` to end."""
        if self._listener is None or self._stopping.is_set():
            return
        self._stopping.set()
        if self._accepting is not None:
            self._accepting.join(2.0)
        self._listener.close()
        try:
            now = os.lstat(self.socket_path)
            if (now.st_dev, now.st_ino) == self._bound:
                os.unlink(self.socket_path)
        except FileNotFoundError:
            pass
        with self._lock:
            flights = list(self._flights.values())
            threads = list(self._threads)
        for flight in flights:
            flight.cancelled.set()
            try:
                flight.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        deadline = time.monotonic() + self.grace_s
        for thread in threads:
            thread.join(max(0.0, deadline - time.monotonic()))

    @property
    def running(self) -> bool:
        return self._listener is not None and not self._stopping.is_set()

    @property
    def unfinished(self) -> int:
        """Connections whose thread still runs: after :meth:`stop`, the handlers that ran past the grace."""
        with self._lock:
            return sum(1 for thread in self._threads if thread.is_alive())

    def counters(self) -> dict[str, Any]:
        """Calls and seconds per tool, and by outcome; ``lists``: how often the session asked for its tools."""
        with self._lock:
            return {"tools": copy.deepcopy(self._counters), "lists": self._lists}

    # ------------------------------------------------------------------ serving
    def _accept(self) -> None:
        assert self._listener is not None
        while not self._stopping.is_set():
            try:
                connection, _ = self._listener.accept()
            except TimeoutError:
                continue
            except OSError:
                if self._stopping.is_set():
                    return
                LOG.exception("workbench broker: accepting a connection failed")
                time.sleep(0.1)
                continue
            if self._stopping.is_set():
                connection.close()
                return
            thread = threading.Thread(target=self._serve, args=(connection,), name="workbench-connection", daemon=True)
            with self._lock:
                self._threads.add(thread)
            thread.start()

    def _serve(self, connection: socket.socket) -> None:
        try:
            with connection:
                if _peer_uid(connection) != os.getuid():
                    self._record({"op": "refused_peer", "time": time.time()})
                    return
                connection.settimeout(REQUEST_TIMEOUT_S)
                try:
                    request = self._read_request(connection)
                except _BadRequest as problem:
                    self._record({"op": "malformed", "time": time.time(), "problem": str(problem)})
                    self._send(connection, {"v": WIRE_VERSION, "error": str(problem)})
                    return
                op = request.get("op")
                if op == "list":
                    described = self.tools.describe()
                    with self._lock:
                        self._lists += 1
                    self._record({"op": "list", "time": time.time(), "tools": [tool["name"] for tool in described]})
                    self._send(connection, {"v": WIRE_VERSION, "tools": described})
                elif op == "call":
                    self._call(connection, request)
                else:
                    problem = f"the operation {str(op)[:100]!r} is not one of the wire ('list', 'call')"
                    self._record({"op": "malformed", "time": time.time(), "problem": problem})
                    self._send(connection, {"v": WIRE_VERSION, "error": problem})
        except Exception:  # noqa: BLE001 - a connection's fault ends that connection, never the broker
            LOG.exception("workbench broker: a connection failed")
        finally:
            with self._lock:
                self._threads.discard(threading.current_thread())

    def _read_request(self, connection: socket.socket) -> dict[str, Any]:
        data = bytearray()
        while b"\n" not in data:
            try:
                chunk = connection.recv(65536)
            except TimeoutError:
                raise _BadRequest(f"no whole request came within {REQUEST_TIMEOUT_S:.0f} s") from None
            if not chunk:
                raise _BadRequest("the connection closed before the request ended")
            data += chunk
            if len(data) > MAX_REQUEST_BYTES:
                raise _BadRequest(f"a request is at most {MAX_REQUEST_BYTES} bytes")
        line = bytes(data[: data.index(b"\n")])
        try:
            request = json.loads(line)
        except ValueError:
            raise _BadRequest("the request is not JSON") from None
        if not isinstance(request, dict):
            raise _BadRequest("a request is a JSON object")
        if request.get("v") != WIRE_VERSION:
            raise _BadRequest(f"this broker speaks version {WIRE_VERSION} of the wire, not {str(request.get('v'))[:20]}")
        return request

    @staticmethod
    def _send(connection: socket.socket, message: Mapping[str, Any]) -> bool:
        try:
            connection.sendall(_encode(message))
        except OSError:
            return False
        return True

    def _call(self, connection: socket.socket, request: dict[str, Any]) -> None:
        name = request.get("tool")
        arguments = request.get("arguments", {})
        arguments = {} if arguments is None else arguments
        flight = _Flight(connection)
        with self._lock:
            self._seq += 1
            seq = self._seq
            self._flights[seq] = flight
        started, clock = time.time(), time.monotonic()
        told_name = _bounded(name) if isinstance(name, str) else None
        self._record({"op": "call_start", "seq": seq, "tool": told_name, "request": _bounded(request.get("request")), "started": started, **arguments_record(arguments)})
        connection.settimeout(SEND_TIMEOUT_S)
        call = CallContext(seq=seq, tool=str(told_name), request=request.get("request"), started=started, cancelled=flight.cancelled,
                           _progress=lambda message: self._progress(flight, message))
        threading.Thread(target=self._watch, args=(flight,), name="workbench-watch", daemon=True).start()
        try:
            outcome = self.tools.run(name, arguments, call)
        except Exception as error:  # noqa: BLE001 - not a tool's fault but the set's; told as an error all the same
            LOG.exception("workbench broker: the call %s could not be run", seq)
            outcome = _sentence("error", f"The Host's broker could not run the call: {type(error).__name__}.", error_type=type(error).__name__, traceback=traceback.format_exc())
        flight.done.set()
        ended, duration = time.time(), time.monotonic() - clock
        cancelled = flight.cancelled.is_set()
        try:
            data = _encode({"v": WIRE_VERSION, "content": outcome.content, "isError": outcome.is_error})
        except (TypeError, ValueError) as error:
            outcome = _sentence("error", f"The tool {name!r} returned a result that is not JSON; the Host has recorded why.",
                                error_type="InvalidResult", traceback=str(error), handler_called=outcome.handler_called, charged=outcome.charged)
            data = _encode({"v": WIRE_VERSION, "content": outcome.content, "isError": True})
        if len(data) > MAX_REPLY_BYTES:
            size = len(data)
            outcome = _sentence("error", f"The result of {name!r} was {size} bytes, more than the {MAX_REPLY_BYTES} a result may be; it was not sent.",
                                error_type="ResultTooLarge", handler_called=outcome.handler_called, charged=outcome.charged)
            data = _encode({"v": WIRE_VERSION, "content": outcome.content, "isError": True})
        if outcome.charged or (outcome.handler_called and getattr(self.tools.tool(name), "quota", None) is not None):
            # On record before the answer leaves the Host: a call a kill cuts after this was answered and stays spent; one
            # cut before it gave nothing and is not (as an interrupted run is not charged).
            self._record({"op": "call_charged", "seq": seq, "tool": told_name}, state_of=told_name)
        delivered = False
        if not cancelled:
            with flight.sending:
                try:
                    connection.sendall(data)
                    delivered = True
                except OSError:
                    pass
        with self._lock:
            self._flights.pop(seq, None)
            key = told_name if told_name in self.tools.names else "(no such tool)"
            counted = self._counters.setdefault(key, {"calls": 0, "seconds": 0.0, **dict.fromkeys(OUTCOMES, 0)})
            counted["calls"] += 1
            counted["seconds"] += duration
            counted[outcome.kind] += 1
        self._record({
            "op": "call",
            "seq": seq,
            "tool": told_name,
            "request": _bounded(request.get("request")),
            "started": started,
            "ended": ended,
            "duration_s": round(duration, 6),
            **arguments_record(arguments),
            "outcome": outcome.kind,
            "is_error": outcome.is_error,
            "handler_called": outcome.handler_called,
            "message": outcome.message,
            "error_type": outcome.error_type,
            "traceback": outcome.traceback,
            "result": result_record(outcome.content),
            "result_bytes": len(data),
            "charged": dict(outcome.charged),
            "cancelled": cancelled,
            "delivered": delivered,
            "after_stop": self._stopping.is_set(),
            **{name: value for name, value in call.notes.items() if name not in CALL_RECORD_FIELDS},
        }, state_of=told_name)

    def _watch(self, flight: _Flight) -> None:
        """Until the call is done: an end closed by the shim (the client cancelled, or is gone) cancels it."""
        while not flight.done.is_set():
            try:
                readable, _, _ = select.select([flight.connection], [], [], 0.25)
                if readable and not flight.done.is_set() and not flight.connection.recv(4096):
                    flight.cancelled.set()
                    return
            except (BlockingIOError, InterruptedError, TimeoutError):
                continue
            except (OSError, ValueError):
                flight.cancelled.set()
                return

    def _progress(self, flight: _Flight, message: str) -> None:
        if flight.cancelled.is_set() or flight.done.is_set():
            return
        with flight.sending:
            try:
                flight.connection.sendall(_encode({"v": WIRE_VERSION, "progress": message[:1000]}))
            except OSError:
                flight.cancelled.set()

    def _record(self, record: Mapping[str, Any], *, state_of: str | None = None) -> None:
        """One line of the record. ``state_of``: a call's tool, whose quota and the budgets are written as ``state_after``,
        read under the record's lock: of two calls that end together the later line holds the later count."""
        with self._log_lock:
            told = dict(record) if state_of is None and record.get("op") not in ("call", "call_charged") else {**record, "state_after": self.tools.state(state_of)}
            line = json.dumps(told, sort_keys=True, ensure_ascii=False, default=repr) + "\n"
            try:
                descriptor = os.open(self.log_path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
                try:
                    data = memoryview(line.encode("utf-8"))
                    while data:
                        data = data[os.write(descriptor, data):]
                finally:
                    os.close(descriptor)
            except OSError:
                LOG.exception("workbench broker: the record of the session's calls could not be written: %s", line[:500])
