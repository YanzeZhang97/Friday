"""The watch: a passive record of a program's calls into the functions of its skill library (framework 0.44.0).

The user's decision of 2026-12-06 (PROJECT.md D114): "Record calls to frozen shared functions and their returns.
Have the host passively record entry into the exact shared implementation, including pure functions, and its return
value when available. An observed entry confirms invocation even if the call raises or the return cannot be
recorded. This should require no Actor-authored logging and give the running program no additional feedback."

A function of the library that calls no tool leaves no row in the public record, and a call that reaches it
through another name leaves nothing a reading of the source can rely on. The watch runs in the worker, beside the
program, on the interpreter's own monitoring interface (:mod:`sys.monitoring`): the interpreter tells it when the
code of a watched function starts, returns, or is left by an exception. Nothing of the program is wrapped,
replaced or renamed, no frame is added to its stack, and nothing is handed to it: the program runs the objects it
would run without the watch.

What is watched is given by the host as pairs of a name and the line its code starts at in the source that runs
(:func:`friday_agent.shared_calls.targets`): the functions the files of the package define at their top level. A
function is known by its code, not by a name the program may bind anew: a function of the same name that the
program defines itself is other code at another line, and is not watched.

Each event goes to the host at once, as a frame of its own (``{"op": "shared", "row": ...}``), so that an entry
is on the host's record before the function returns, whatever comes after it:

``{"kind": "watching", "functions": n}``
    sent once, before the source is loaded: the watch is on. A record without it shows nothing either way.
``{"kind": "entered", "n": k, "function": name, "line": line, "by": [[name, line], ...]}``
    the code of a watched function started. ``by``: the functions of the program on the stack when it did, the
    outermost first, each with the line it was at (the last is the caller).
``{"kind": "returned", "n": k, "type": name of the type, "value": ...}``
    it returned. The value is told when it is one of the plain values of :func:`plain`, read without calling
    any code of the program; otherwise ``"not_recorded"`` says why, and the entry stands.
``{"kind": "raised", "n": k, "exception": name of the type}``
    it was left by an exception.
``{"kind": "end", "entries": {"name:line": count}, "rows_at_most": N}``
    sent when the program has ended: how often each function was entered in all. Of one function the first
    :data:`MAX_ROWS` entries are told row by row; later ones are counted, except the first entry of the function in
    each step the planner executes, which is told too (framework 1.0.0rc1).

Framework 1.0.0rc1 (design of Friday 1.0, §2 item 2): the host attributes an entry to the step of the planner that was
open when it came (the ``under`` the host adds to each row), and the ledger of the library reads a function's rows by
step. With the first :data:`MAX_ROWS` entries only, a function the program enters often was attributed to the first
steps of a run and to none after them. So at least one row of each function is told for each step: the watch knows a
step is open while the code of the planner's :meth:`~friday_agent.isolation.planner.Planner.execute` runs, which is
exactly from the planner's ``step_start`` row to its ``step`` row; it tells nothing more of the step and the rows keep
their form. ``rows_at_most`` stays :data:`MAX_ROWS`: the bound of the rows told outside the planner's steps.

A failure of the watch is the watch's: it is caught here and never reaches the program.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Callable, Sequence
from typing import Any

import numpy as np

from . import planner

MAX_ROWS = 64  # entries of one function that are told row by row; further entries are counted (but the first in each step of the planner is told)
STEP_CODE = planner.Planner.execute.__code__  # while this code runs, a step of the planner is open (framework 1.0.0rc1)
MAX_FRAMES = 12  # frames of the program told of where an entry came from
MAX_NAME = 80
MAX_TEXT = 200  # characters of a text that is told as a returned value
MAX_ITEMS = 16  # items of a list, a tuple, a dict or an array that are told
MAX_DEPTH = 3
NAME = "friday-shared-calls"
# The scalar types of NumPy itself, by identity: an object is asked nothing to find out whether it is one.
_SCALARS = frozenset(kind for kind in vars(np).values() if isinstance(kind, type) and issubclass(kind, np.generic) and kind.__module__ == "numpy")
_NAME_OF = type.__dict__["__name__"].__get__


class NotPlain(Exception):
    """A value the watch does not record: reading it could run code of the program, or it is too large."""


def plain(value: Any, depth: int = 0) -> Any:
    """``value`` as plain data, or :class:`NotPlain`. No code of the program is called to read it.

    ``None``, a ``bool``, an ``int``, a finite ``float`` and a ``str`` of at most :data:`MAX_TEXT` characters are
    told as they are; a ``list``, a ``tuple`` or a ``dict`` with texts as keys of at most :data:`MAX_ITEMS` such
    values, to a depth of :data:`MAX_DEPTH`; a NumPy scalar as its Python value; a NumPy array of numbers or
    booleans by its shape and type, with its values when it has at most :data:`MAX_ITEMS`. Only objects of
    exactly these types are read: an object of a class of the program, or of a subclass of one of these, is not.
    """
    kind = type(value)
    if value is None or kind is bool:
        return value
    if kind is int:
        if abs(value) >= 10**18:
            raise NotPlain("a whole number of more than 18 digits")
        return value
    if kind is float:
        return value if math.isfinite(value) else {"float": repr(value)}
    if kind is str:
        if len(value) > MAX_TEXT:
            raise NotPlain(f"a text of {len(value)} characters")
        return value
    if kind in _SCALARS:
        return plain(value.item(), depth)
    if kind is np.ndarray:
        if value.dtype.kind not in "biuf":
            raise NotPlain(f"an array of the type {value.dtype}")
        told: dict[str, Any] = {"array": {"shape": [int(side) for side in value.shape], "dtype": str(value.dtype)}}
        if value.size <= MAX_ITEMS:
            told["array"]["values"] = plain(value.tolist(), depth)
        return told
    if depth >= MAX_DEPTH:
        raise NotPlain("a value nested more deeply than is recorded")
    if kind in (list, tuple):
        if len(value) > MAX_ITEMS:
            raise NotPlain(f"a {kind.__name__} of {len(value)} items")
        return [plain(item, depth + 1) for item in value]
    if kind is dict:
        if len(value) > MAX_ITEMS or any(type(key) is not str or len(key) > MAX_NAME for key in value):
            raise NotPlain("a dict of more items than are recorded, or with keys that are no short texts")
        return {key: plain(item, depth + 1) for key, item in value.items()}
    raise NotPlain("a value of a type that is not recorded")


def _type_name(value: Any) -> str:
    try:
        return str(_NAME_OF(type(value)))[:MAX_NAME]  # the name the type was made with, read without asking a class of the program
    except Exception:  # noqa: BLE001 - a name is told beside the entry and never keeps it from being told
        return "?"


class Watch:
    """The watch of one program (see the module's text). ``send`` takes one row and gives it to the host."""

    def __init__(self, send: Callable[[dict[str, Any]], None], targets: Sequence[Sequence[Any]], *, source_file: str) -> None:
        self._send = send
        self._file = source_file
        self._targets = {(str(name), int(line)) for name, line in targets}
        self._entries: dict[tuple[str, int], int] = {}
        self._open: list[tuple[Any, int]] = []  # the entries that have not ended: the code, and the number of the entry (0: counted, no row)
        self._n = 0
        self._tool: int | None = None
        self._steps: list[int] = []  # the steps of the planner that are open, innermost last, each by its number in this run (from 1)
        self._steps_opened = 0
        self._told_in_step: set[tuple[tuple[str, int], int]] = set()  # (function, step) of which a row was told

    # ------------------------------------------------------------------------------------------ on and off
    def start(self) -> bool:
        """Turn the watch on, before the source is loaded. False, with a row that says why, when it cannot be."""
        monitoring = getattr(sys, "monitoring", None)
        if monitoring is None:
            self._tell({"kind": "unavailable", "why": "this interpreter has no monitoring interface (Python 3.12 and later have one)"})
            return False
        tool = next((number for number in (monitoring.PROFILER_ID, 3, 4) if monitoring.get_tool(number) is None), None)
        if tool is None:
            self._tell({"kind": "unavailable", "why": "no tool of the interpreter's monitoring interface is free"})
            return False
        events = monitoring.events
        try:
            monitoring.use_tool_id(tool, NAME)
            monitoring.restart_events()  # code an earlier watch of this process was told to leave out is asked about again
            monitoring.register_callback(tool, events.PY_START, self._started)
            monitoring.register_callback(tool, events.PY_RETURN, self._returned)
            monitoring.register_callback(tool, events.PY_UNWIND, self._unwound)
            monitoring.set_events(tool, events.PY_START | events.PY_RETURN | events.PY_UNWIND)
        except Exception as error:  # noqa: BLE001 - a watch that cannot be set leaves the program as it is
            self._tell({"kind": "unavailable", "why": f"the monitoring interface refused the watch: {type(error).__name__}"})
            return False
        self._tool = tool
        self._tell({"kind": "watching", "functions": len(self._targets)})
        return True

    def stop(self) -> None:
        """Turn the watch off and tell how often each function was entered in all. Safe to call when it never started."""
        if self._tool is None:
            return
        monitoring = sys.monitoring
        try:
            monitoring.set_events(self._tool, 0)
            for event in (monitoring.events.PY_START, monitoring.events.PY_RETURN, monitoring.events.PY_UNWIND):
                monitoring.register_callback(self._tool, event, None)
            monitoring.free_tool_id(self._tool)
        except Exception:  # noqa: BLE001
            pass
        self._tool = None
        self._tell({"kind": "end", "entries": {f"{name}:{line}": count for (name, line), count in sorted(self._entries.items())}, "rows_at_most": MAX_ROWS})

    # ------------------------------------------------------------------------------------------ the events
    def _tell(self, row: dict[str, Any]) -> None:
        try:
            self._send(row)
        except Exception:  # noqa: BLE001 - what cannot be told is not told; the program is not the one to hear of it
            pass

    def _watched(self, code: Any) -> tuple[str, int] | None:
        if code.co_filename != self._file:
            return None
        key = (code.co_name, code.co_firstlineno)
        return key if key in self._targets else None

    def _started(self, code: Any, _offset: int) -> Any:
        try:
            if code is STEP_CODE:
                self._steps_opened += 1
                self._steps.append(self._steps_opened)
                return None  # the planner's step: asked about again at every step
            key = self._watched(code)
            if key is None:
                return sys.monitoring.DISABLE  # other code: the interpreter does not ask about it again
            count = self._entries[key] = self._entries.get(key, 0) + 1
            step = self._steps[-1] if self._steps else 0
            first_in_step = bool(step) and (key, step) not in self._told_in_step
            if count > MAX_ROWS and not first_in_step:
                self._open.append((code, 0))
                return None
            if step:
                self._told_in_step.add((key, step))
            self._n += 1
            self._open.append((code, self._n))
            by: list[list[Any]] = []
            frame = sys._getframe(1).f_back
            while frame is not None and len(by) < MAX_FRAMES:
                other = frame.f_code
                if other.co_filename == self._file and other.co_name != "<module>":
                    by.append([other.co_name[:MAX_NAME], frame.f_lineno])
                frame = frame.f_back
            self._tell({"kind": "entered", "n": self._n, "function": key[0], "line": key[1], "by": by[::-1]})
        except Exception:  # noqa: BLE001
            pass
        return None

    def _ended(self, code: Any) -> int | None:
        """The number of the entry of ``code`` that ends now (the innermost that is open); None when the watch holds none."""
        for index in range(len(self._open) - 1, -1, -1):
            if self._open[index][0] is code:
                return self._open.pop(index)[1]
        return None

    def _step_ended(self, code: Any) -> bool:
        if code is not STEP_CODE:
            return False
        if self._steps:
            self._steps.pop()
        return True

    def _returned(self, code: Any, _offset: int, value: Any) -> Any:
        try:
            if self._step_ended(code):
                return None
            if self._watched(code) is None:
                return sys.monitoring.DISABLE
            number = self._ended(code)
            if not number:
                return None
            row: dict[str, Any] = {"kind": "returned", "n": number, "type": _type_name(value)}
            try:
                row["value"] = plain(value)
            except NotPlain as why:
                row["not_recorded"] = str(why)
            except Exception:  # noqa: BLE001
                row["not_recorded"] = "the value could not be read"
            self._tell(row)
        except Exception:  # noqa: BLE001
            pass
        return None

    def _unwound(self, code: Any, _offset: int, exception: Any) -> Any:
        try:
            if self._step_ended(code):
                return None
            if self._watched(code) is None:
                return None
            number = self._ended(code)
            if number:
                self._tell({"kind": "raised", "n": number, "exception": _type_name(exception)})
        except Exception:  # noqa: BLE001
            pass
        return None
