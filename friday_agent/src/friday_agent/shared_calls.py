"""The host's record of a program's calls into the functions of its skill library, and what is read from it (framework 0.44.0).

The user's decision of 2026-12-06 (PROJECT.md D114): "Record calls to frozen shared functions and their returns.
Have the host passively record entry into the exact shared implementation, including pure functions, and its return
value when available. An observed entry confirms invocation even if the call raises or the return cannot be
recorded. This should require no Actor-authored logging and give the running program no additional feedback." And:
"In formal runs, the host records execution; the Curator interprets decision use from the authorized caller code
and the path taken in that run."

The record is made in the worker (:mod:`friday_agent.isolation.watch`) and kept by the host, beside its summary of
the run (:data:`FILE`, one row a line), outside the public record of the run. This module is the host's side of it
and runs nothing:

:func:`targets`
    the functions that are watched in a source that runs: every function a file of the package defines at its top
    level, with the line its code starts at and the file that holds it. A function of the same name that the
    session's own program defines is not among them: it is other code.
:func:`calls`
    the rows of a record as calls: each entry with what called it, where in the run it happened, and how it ended.
:func:`of_function`
    what a record shows of one function of the package: ``observed`` when its code was entered (whatever name the
    program called it by, and whether or not it returned), ``not_executed`` when the watch was on from before the
    source was loaded until the program ended and the function was never entered, and ``no_record`` otherwise. A
    record that stops before the program ended (a run that was stopped) shows the entries it holds and cannot show
    that a function did not run. An entry that the count at the end of the run holds is ``observed`` also when the
    row of the entry itself is missing: what is then not on record is from where it was called and what it returned
    (framework 0.45.0).
:func:`text`
    the calls of the runs a session of the Curator is given, for it to read beside the code of the caller.

Whether a caller acted on what a function returned is no part of this record: it holds what was entered, from
where, and what came back.
"""

from __future__ import annotations

import ast
import json
import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import skill_package
from friday_agent.isolation import watch

FILE = "shared_calls.jsonl"
EXECUTION = ("observed", "not_executed", "no_record")


def targets(source: str) -> list[dict[str, Any]]:
    """The functions of the skill library in a source that runs: ``{"function", "line", "part"}``, in the order of the source.

    ``line`` is the line the code of the function starts at (its first decorator, when it has one: that is the
    line the interpreter gives the code), ``part`` the file of the package that holds it
    (:func:`friday_agent.skill_package.parts_of`). A source that was not assembled from a package holds none.
    """
    parts = skill_package.parts_of(source)
    found = []
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            line = min([node.lineno, *[item.lineno for item in node.decorator_list]])
            part = skill_package.part_of_line(parts, node.lineno)
            if part.startswith(skill_package.PART_PACKAGE):
                found.append({"function": node.name, "line": line, "part": part})
    return found


class Writer:
    """Keeps the rows of one run's record on the host as they come: one row a line, written through at once."""

    def __init__(self, path: Path | str, watched: Sequence[Mapping[str, Any]]) -> None:
        self.path = Path(path)
        self.rows = 0
        self._stream = open(self.path, "x", encoding="utf-8")  # noqa: SIM115 - closed by close()
        os.chmod(self.path, 0o600)
        self({"kind": "asked", "functions": [dict(item) for item in watched], "rows_of_one_function_at_most": watch.MAX_ROWS})

    def __call__(self, row: Mapping[str, Any]) -> None:
        self._stream.write(json.dumps(dict(row), sort_keys=True) + "\n")
        self._stream.flush()
        self.rows += 1

    def close(self) -> None:
        self._stream.close()


def read(path: Path | str) -> list[dict[str, Any]] | None:
    """The rows of a record on the host; None when the run has none."""
    path = Path(path)
    if not path.is_file():
        return None
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def state(rows: Sequence[Mapping[str, Any]] | None) -> dict[str, Any]:
    """Whether a record can show that a function did not run: the watch was on, and it was on until the program ended.

    ``watched``: by ``(function, line)``, the part that holds it, as the host asked for it. ``on``: the worker said
    the watch was on before the source was loaded. ``complete``: it also said, when the program had ended, how
    often each function was entered. ``why_not``: what the worker said when the watch could not be set.
    """
    if rows is None:
        return {"record": False, "on": False, "complete": False, "watched": {}, "why_not": "the run has no record of the calls into its skill library"}
    asked = next((row for row in rows if row.get("kind") == "asked"), None)
    on = any(row.get("kind") == "watching" for row in rows)
    end = next((row for row in rows if row.get("kind") == "end"), None)
    unavailable = next((row.get("why") for row in rows if row.get("kind") == "unavailable"), None)
    return {"record": True, "on": on, "complete": on and end is not None, "watched": {(item["function"], int(item["line"])): item["part"] for item in (asked or {}).get("functions") or ()},
            "entries": dict((end or {}).get("entries") or {}), "rows_at_most": (end or {}).get("rows_at_most"),
            "why_not": unavailable or (None if on else "the worker did not say that the watch was on")}


def calls(rows: Sequence[Mapping[str, Any]] | None, source: str | None = None) -> list[dict[str, Any]]:
    """The entries a record holds, in order, each as one call.

    ``{"n", "function", "line", "part", "by" (the functions of the program on the stack, the outermost first, each
    ``{"function", "line", "part", "line_in_part"}``), "caller" (the last of them, or None for a call from the top level or from
    the planner), "calls_served_before", "under" (the step of the planner that was open), "ended": "returned" |
    "raised" | None, "value" / "not_recorded" / "type" / "exception"}``. ``source``: the source that ran, to name
    the part of each line; without it the parts of the callers are left out.
    """
    if not rows:
        return []
    told = state(rows)
    parts = skill_package.parts_of(source) if source is not None else None

    def place(line: int) -> dict[str, Any]:
        # Framework 0.45.0: the line a frame was at is told as a line of the file that holds it, which is the file a role can open; `line` stays
        # the line of the source that ran. 0.44.0 told the line of the assembled source beside the name of the file.
        if parts is None:
            return {}
        first = max((start for start, _name in parts if start <= line), default=1)
        return {"part": skill_package.part_of_line(parts, line), "line_in_part": line - first + 1}

    found: dict[int, dict[str, Any]] = {}
    for row in rows:
        kind = row.get("kind")
        if kind == "entered":
            by = [{"function": name, "line": line, **place(line)} for name, line in row.get("by") or ()]
            found[row["n"]] = {"n": row["n"], "function": row["function"], "line": row["line"], "part": told["watched"].get((row["function"], row["line"])), "by": by, "caller": by[-1] if by else None,
                               "calls_served_before": row.get("calls_served_before"), "under": row.get("under"), "ended": None}
        elif kind in ("returned", "raised") and row.get("n") in found:
            call = found[row["n"]]
            call["ended"] = kind
            call.update({key: row[key] for key in ("type", "value", "not_recorded", "exception") if key in row})
    return [found[number] for number in sorted(found)]


def of_function(rows: Sequence[Mapping[str, Any]] | None, function: str, *, file: str | None = None, source: str | None = None) -> dict[str, Any]:
    """What a record shows of one function of the package running (see the module's text).

    ``file``: the file of the package that defines the function; with it only the code in that file counts.
    Returned: ``state`` (one of :data:`EXECUTION`), ``why``, ``entries`` (how often it was entered, in all when the
    record says so, else as far as the rows tell), and ``calls`` (the rows of its entries, :func:`calls`).
    """
    told = state(rows)
    if not told["record"]:
        return {"state": EXECUTION[2], "why": told["why_not"], "entries": 0, "calls": []}
    part = None if file is None else f"{skill_package.PART_PACKAGE}{file}"
    watched = sorted(key for key, where in told["watched"].items() if key[0] == function and (part is None or where == part))
    mine = [call for call in calls(rows, source) if call["function"] == function and (part is None or call["part"] == part)]
    counted = sum(count for key, count in told["entries"].items() if any(key == f"{name}:{line}" for name, line in watched))
    if mine:
        return {"state": EXECUTION[0], "why": f"the host recorded {max(len(mine), counted)} entr{'y' if max(len(mine), counted) == 1 else 'ies'} into its code in the package", "entries": max(len(mine), counted), "calls": mine}
    if counted:
        # Framework 0.45.0 (the user, 2026-12-06, PROJECT.md D115: "If an end-of-run count establishes one invocation but its individual row is
        # missing, preserve the execution finding and mark the unavailable return accordingly."). The worker counts every entry and tells the
        # count when the program has ended; a row of an entry that did not reach the record takes nothing from that count. 0.44.0 read such a
        # record as one that holds no entry, and said `not_executed`.
        return {"state": EXECUTION[0], "entries": counted, "calls": [], "rows_missing": counted,
                "why": f"the count the worker told at the end of the run holds {counted} entr{'y' if counted == 1 else 'ies'} into its code in the package; no row of an entry reached the record, "
                       "so from where it was called and what it returned are not on record"}
    if not watched:
        return {"state": EXECUTION[2], "why": "the function was not among those the host watched in that run", "entries": 0, "calls": []}
    if not told["on"]:
        return {"state": EXECUTION[2], "why": f"the calls of that run were not recorded: {told['why_not']}", "entries": 0, "calls": []}
    if not told["complete"]:
        return {"state": EXECUTION[2], "why": "the record of that run's calls stops before the program ended and holds no entry into it: that does not show that it never ran", "entries": 0, "calls": []}
    return {"state": EXECUTION[1], "why": "the host watched its code in the package from before the program was loaded until it ended, and recorded no entry into it", "entries": 0, "calls": []}


def summary(rows: Sequence[Mapping[str, Any]] | None) -> dict[str, Any]:
    """For the host's summary of a run: whether the watch was on and complete, and how often each watched function was entered."""
    told = state(rows)
    found = calls(rows)
    by_function: dict[str, int] = {}
    for call in found:
        by_function[call["function"]] = by_function.get(call["function"], 0) + 1
    for key, count in (told.get("entries") or {}).items():
        name = key.rsplit(":", 1)[0]
        by_function[name] = max(by_function.get(name, 0), int(count))
    return {"file": FILE, "on": told["on"], "complete": told["complete"], "why_not": told["why_not"], "functions_watched": len(told["watched"]), "entries_by_function": dict(sorted(by_function.items())),
            "rows_of_one_function_at_most": told.get("rows_at_most") or watch.MAX_ROWS}


def _value(call: Mapping[str, Any], *, complete: bool | None = None) -> str:
    """How one entry ended, as far as the record tells. ``complete``: whether the record runs to the end of the program (None: not said)."""
    if call.get("ended") == "raised":
        return f"left by an exception (`{call.get('exception')}`)"
    if call.get("ended") != "returned":
        # Framework 0.45.0: an entry whose end is not on record is told as that, with the reason where the record gives one.
        if complete is False:
            return "only the entry is on record: the record stops before the program ended, so whether it returned, and what, is not known"
        if complete is True:
            return "only the entry is on record: no row of how it ended reached the record, so what it returned is not known"
        return "only the entry is on record: no return of it is"
    if "value" in call:
        return f"returned `{json.dumps(call['value'], ensure_ascii=False)}`"
    return f"returned; the value is not on record ({call.get('not_recorded')}; its type: `{call.get('type')}`)"


def call_line(call: Mapping[str, Any], *, complete: bool | None = None) -> str:
    """One call in words a role may read: what was entered, from where, where in the run, and what came back."""
    caller = call.get("caller")
    whence = "from the top level of the source or from the planner" if caller is None else f"from `{caller['function']}` ({caller.get('part') or 'the source'}, line {caller.get('line_in_part', caller['line'])})"
    under = call.get("under") or {}
    where = (f"while the planner executed `{under.get('skill')}` (step {under.get('index')}), " if under.get("skill") is not None else "") + f"after {call.get('calls_served_before')} tool call(s) of the run"
    return f"`{call['function']}` ({call.get('part') or 'the package'}) was entered {whence}, {where}: {_value(call, complete=complete)}"


def run_lines(item: Mapping[str, Any]) -> list[str]:
    """What the record of one run holds, as the lines of a text: every entry it lists, the entries that are counted and not listed, and the functions that were never entered (framework 0.45.0: one rule for the text of every role)."""
    told = state(item.get("rows"))
    if not told["record"]:
        return ["- This run has no record of this kind: it was made before the host kept one. It shows nothing either way of a function that calls no tool."]
    if not told["on"]:
        return [f"- The calls of this run were not recorded: {told['why_not']}. It shows nothing either way."]
    found = calls(item["rows"], item.get("source"))
    lines = [f"- The host watched {len(told['watched'])} function(s) of the library" + (" until the program ended." if told["complete"] else "; the record stops before the program ended, so a function with no entry below may still have run.")]
    lines += [f"- {call_line(call, complete=told['complete'])}." for call in found]
    counted_only: set[str] = set()
    for key, count in sorted((told.get("entries") or {}).items()):
        name = key.rsplit(":", 1)[0]
        listed = sum(1 for call in found if call["function"] == name)
        if count > listed and listed == 0:
            # The count at the end of the run establishes the entries; their own rows are not on the record.
            counted_only.add(name)
            lines.append(f"- `{name}` was entered {count} time{'' if count == 1 else 's'}, by the count the worker told when the program had ended. Only that is known of {'it' if count == 1 else 'them'}: no row of an entry reached the "
                         "record, so from where it was called and what it returned are not on record.")
        elif count > listed:
            lines.append(f"- `{name}` was entered {count} times in all; the first {listed} are listed above, and of the others only the count is known.")
    entered = {call["function"] for call in found} | counted_only
    never = sorted({name for name, _line in told["watched"]} - entered)
    if never and told["complete"]:
        lines.append("- No entry was recorded into: " + ", ".join(f"`{name}`" for name in never) + ".")
    return lines


HEAD = (
    "# Calls into the functions of the library, as the host recorded them",
    "",
    "For each run below the host watched the code of every function the files of the library define, from before the program",
    "was loaded until it ended. It recorded each entry into that code, the function of the program that made the call, where",
    "in the run it happened, and what came back. The program does not take part in this and is told nothing of it. A function",
    "is known by its code: a function of the same name that a program defines itself is other code and is not listed.",
    "",
    "What this record shows is that the code ran, and what it returned. What the caller then did with that value is not in",
    "it: that is read from the code of the caller and from the path the run took, in the public record of that run. A run of",
    f"a library that holds no function is not listed. Of one function the first {watch.MAX_ROWS} entries of a run are listed, and later",
    "ones are counted. Where only an entry is known, and not how it ended, the line says so.",
    "",
    "Each run is told with what ran in it: a task's own program, or a copy of one that a session adapted to a candidate of the",
    "library, and what the run was made for.",
    "",
)


def text(runs: Sequence[Mapping[str, Any]]) -> str:
    """``shared_calls.md`` for a session of the Curator: the calls of each run it is given, by run.

    ``runs``: ``{"run", "program" (what ran, in words), "library", "rows", "source"}``; ``rows`` None for a run
    that has no record. Only what the record holds is told.
    """
    lines = list(HEAD)
    if not runs:
        return "\n".join([*lines, "No run you are given has such a record.", ""])
    for item in runs:
        lines += [f"## Run `{item['run']}`", "", f"- What ran: {item['program']}, with the library `{item['library']}`{item.get('library_note') or ''}.", *run_lines(item), ""]
    return "\n".join(lines)


ACTOR_HEAD = (
    "# Calls into the functions of the library in the runs you are given, as the host recorded them",
    "",
    "While each of these runs was made, the host watched the code of every function the files of the library define, from before",
    "the program was loaded until it ended, and recorded each entry into that code: the function of the program that made the",
    "call, where in the run it happened, and what came back. The program that ran took no part in this and was told nothing of",
    "it: what a program observes while it runs is what it was. The record is given to you afterwards, for the runs you are handed",
    "and no other, each under the name it has in this workspace, with the frozen program and the version of the library that ran.",
    "",
    "A function is known by its code: a function of the same name that a program defines itself is other code and is not listed.",
    "The record shows that the code of a function ran and, where it is on record, what it returned. Where only the entry is",
    "known, the line says so. What the caller then did with a returned value is not in the record: that is in the code of the",
    f"caller and in the path the run took (`evidence/`). Of one function the first {watch.MAX_ROWS} entries of a run are listed, and",
    "later ones are counted.",
    "",
)


def actor_text(runs: Sequence[Mapping[str, Any]], *, adaptation: bool = False) -> str:
    """``shared_calls.md`` for a session of the Actor that repairs a program or adapts a copy (framework 0.45.0): the calls of each run it is handed, by the name the run has in its workspace.

    ``runs``: ``{"run" (the name in the workspace), "program" (what ran, in words, with the version of the
    library), "rows", "source", "valid", "library_defines_functions"}``. Only what the record holds is told.
    """
    lines = list(ACTOR_HEAD)
    if adaptation:
        lines += ["The runs you are given are runs of the program in `previous/` with the version of the library that was released then. The", "candidate in `package/` had not run when they were made: a function it adds is in none of these records.", ""]
    if not runs:
        return "\n".join([*lines, "You are given no run.", ""])
    for item in runs:
        lines += [f"## Run `{item['run']}`", "", f"- What ran: {item['program']}."]
        if not item.get("valid", True):
            lines += ["- This run was not valid: nothing of it is read.", ""]
        elif not item.get("library_defines_functions", True) and not state(item.get("rows"))["watched"]:
            lines += ["- The library that ran with it defined no function, so there was nothing to record.", ""]
        else:
            lines += [*run_lines(item), ""]
    return "\n".join(lines)
