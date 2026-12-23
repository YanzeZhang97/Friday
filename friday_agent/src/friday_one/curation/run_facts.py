"""What the records of a run of a copy show beside its reading (Friday 1.0.1): three facts, for the Host's record only.

A gate reads one thing of a run: whether the entry was entered and the copy met. The files the run left hold more, and
three facts of it are kept on the experiment (``readings.run_facts``, by run), computed from those files alone:

* ``exercise``: which functions of the entry's code the run entered and how often (the Host's record of calls, of the
  functions reachable from the entry), and the tool calls issued under it (those whose stack holds the entry), with the
  number that send control steps. It tells a run that carried the operation out from one that only answered a call.
* ``reference``: whether the run went through the same simulator states as the original's run from the same start, or
  the first control step at which it did not, with the call served there. It describes; no decision reads it.
* ``signature``, of a run that did not meet: the exceptions its record marks in a field no program writes, in their order,
  with the control steps sent before each (:func:`signature`), and apart from them (``said``) the sentences of the steps that failed.

**Host-only.** A run of a held-back start has its facts here too. No answer of a tool and no text of a role holds one.

**Never in the way.** A fact that cannot be computed is written as ``{"not_available": why}``: a record that is missing or
of another form stops nothing, and what is not known is not claimed.
"""

from __future__ import annotations

import ast
import functools
import json
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

KEY = "run_facts"
OF_THE_PLANNER = {"observation": "observe", "conclusion": "conclude"}  # the planner's rows whose ``error`` it sets itself, with the function it called
NO_FACTS = "observe returned no mapping of facts"  # an ``error`` of an observation that is no exception
KEPT_REFERENCES = 8  # runs of originals whose states are held: a gate goes through few starts, copy after copy
MOST = 300  # characters of why a fact is not available


# ------------------------------------------------------------------------------------------------ what a run raised
def signature(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The failures a public record holds, in their order: ``raises``, the exceptions the record marks in a field no program
    writes, and ``said``, the steps that failed with the sentence on record. Each with the control steps sent before it.

    A field no program writes is one of three: the ``error`` of a program's end, which the worker sets when an exception
    left the program; the ``error`` of an observation and the ``error`` of the conclusion, which the planner sets when
    the function it called raised. **A step is none of them.** Where ``execute`` raised, the planner words that in the
    step's ``evidence``, the field that otherwise holds what the program returned: a program can return the same words, and one
    that catches its exceptions returns words of its own. So of a step only the sentence is kept, under ``said``, and
    nothing is read from it. A tool call that raised is not kept as a raise either: programs catch such calls and go on.

    ``alive``: whether the first raise came while the episode ran (a program may well raise because its episode was over)."""
    raises: list[dict[str, Any]] = []
    said: list[dict[str, Any]] = []
    steps, termination = 0, None
    for row in rows:
        if row.get("record") == "step":
            steps += 1
            continue
        event = row.get("event")
        if event == "episode_end":
            termination = row.get("termination_reason")
        elif event == "program_end":
            error = row.get("error")
            details = error.get("details") if isinstance(error, Mapping) and isinstance(error.get("details"), Mapping) else {}
            if row.get("ending") == "result" and row.get("ok") is False and details.get("exception_type"):
                raises.append({"in": "program", "error": str(error.get("message")), "steps": steps})
        elif event == "skill_search" and isinstance(planner := row.get("planner"), Mapping):
            kind = planner.get("kind")
            if kind == "step" and (planner.get("execution") or {}).get("status") == "failed":
                said.append({"skill": planner.get("skill"), "evidence": str(planner["execution"].get("evidence") or ""), "steps": steps})
            elif kind in OF_THE_PLANNER and planner.get("error") and planner["error"] != NO_FACTS:
                raises.append({"in": OF_THE_PLANNER[kind], "error": str(planner["error"]), "steps": steps})
    return {"raises": raises, "said": said, "steps": steps, "ended": termination, "alive": bool(raises) and (termination == "program_end" or raises[0]["steps"] < steps)}


def same_raises(signatures: Sequence[Mapping[str, Any]]) -> bool:
    """Whether two runs or more raised the same: each holds an exception among its ``raises``, the first while its episode ran,
    the sequences of (where, exception text) are equal, and as many control steps came before the first."""

    def key(told: Mapping[str, Any]) -> Any:
        found = told.get("raises") or ()
        return None if not found or not told.get("alive") else (found[0]["steps"], tuple((item["in"], item["error"]) for item in found))

    keys = [key(told) for told in signatures]
    return len(keys) > 1 and keys[0] is not None and all(item == keys[0] for item in keys)


# ------------------------------------------------------------------------------------------------ what of the entry ran
def exercise(rows: Sequence[Mapping[str, Any]], calls: Sequence[Mapping[str, Any]] | None, *, closure: Iterable[str] | None, roots: Iterable[str]) -> dict[str, Any]:
    """Which functions of ``closure`` a run entered, and the tool calls whose stack holds one of ``roots``. ``functions`` or
    ``tools`` is None where the record does not say (a record of calls that stops before the program ended, or no library
    to read the ``closure`` from; no origin of any call): then nothing is known, which is not the same as nothing."""
    from friday_agent import shared_calls
    from friday_agent.isolation.planner import MOTION_TOOLS

    names, roots = set(closure or ()), set(roots)
    watch = shared_calls.state(calls)
    functions: Counter[str] | None = None
    if watch["complete"] and names:
        functions = Counter()
        for place, count in watch["entries"].items():
            if (name := place.rsplit(":", 1)[0]) in names and count:
                functions[name] += int(count)
    served = next((row.get("tools_served") for row in rows if row.get("event") == "program_end"), None)
    origins = [row for row in rows if row.get("event") == "call_origin"]
    tools: Counter[str] | None = None
    if origins or served == []:
        tools = Counter(str(row.get("tool")).rsplit(".", 1)[-1] for row in origins if any(str(frame[0]) in roots for frame in row.get("by") or ()))
    return {"functions": None if functions is None else dict(sorted(functions.items())), "of": len(names), "tools": None if tools is None else dict(sorted(tools.items())),
            "acts": None if tools is None else sum(count for tool, count in tools.items() if tool in MOTION_TOOLS)}


def closure_of(package: Path, draft: Any) -> set[str]:
    """The functions of the library a run of the entry may enter: the entry's own and all they reach by name."""
    from friday_one.curation import lift

    tree = ast.parse("\n\n".join(path.read_text(encoding="utf-8") for path in sorted(package.glob("*.py"))))
    return {node.name for node in lift.closure(tree, sorted({draft.root, *draft.functions})) if isinstance(node, ast.FunctionDef)}


# ------------------------------------------------------------------------------------------------ the original's run
def _digest(value: Any) -> str:
    array = value.get("$array") if isinstance(value, Mapping) else None
    return str(array["sha256"]) if isinstance(array, Mapping) and array.get("sha256") else json.dumps(value, sort_keys=True)


def states(rows: Iterable[Mapping[str, Any]]) -> list[str]:
    """The simulator state after the reset and after every control step, as the host's record of a run has them, each by its digest."""
    found = [row for row in rows if row.get("record") in ("reset", "step") and row.get("sim_state") is not None]
    return [_digest(row["sim_state"]) for row in found]


def first_difference(mine: Sequence[str], theirs: Sequence[str]) -> int | None:
    """The place in the two sequences at which they part (a sequence that ends before the other parts there); None: equal."""
    if list(mine) == list(theirs):
        return None
    return next((n for n, (a, b) in enumerate(zip(mine, theirs, strict=False)) if a != b), min(len(mine), len(theirs)))


def against(rows: Sequence[Mapping[str, Any]], mine: Sequence[str], theirs: Sequence[str]) -> dict[str, Any]:
    """``{"equal_states": True}``, or the first control step of the run whose state is another than the original's there, with
    the call it was sent in and its stack. The steps are the public record's; the host's count holds those of the settling
    before them, and a difference there is told as step 0."""
    if not mine or not theirs:
        raise ValueError("a record without simulator states")
    at = first_difference(mine, theirs)
    if at is None:
        return {"equal_states": True}
    sent = [row for row in rows if row.get("record") == "step"]
    step = max(0, at - (len(mine) - 1 - len(sent)))
    call = sent[step - 1].get("call_index") if 0 < step <= len(sent) else None
    origin = next((row for row in rows if row.get("event") == "call_origin" and row.get("call_index") == call), {}) if call is not None else {}
    return {"equal_states": False, "first_difference": step, "steps": len(sent), "original_steps": len(sent) + len(theirs) - len(mine),
            "tool": origin.get("tool"), "by": [str(frame[0]) for frame in origin.get("by") or ()]}


# ------------------------------------------------------------------------------------------------ the reading
class Reader:
    """Reads the three facts of a run from its files: ``run.directory`` (the public record) and ``run.host_dir`` (the host's),
    beside which the run of the original has its own."""

    def __init__(self) -> None:
        self._states: dict[Path, list[str]] = {}

    def _of_original(self, directory: Path) -> list[str]:
        from friday_agent.rows import read_rows

        if directory not in self._states:
            while len(self._states) >= KEPT_REFERENCES:
                self._states.pop(next(iter(self._states)))
            self._states[directory] = states(read_rows(directory, "host"))
        return self._states[directory]

    @staticmethod
    def _exercise(rows: Sequence[Mapping[str, Any]], host: Path, bundle: Path, draft: Any) -> dict[str, Any]:
        from friday_agent import shared_calls
        from friday_one.curation import lift

        closure, _broken = _or_why(lambda: closure_of(Path(bundle) / lift.PACKAGE_DIR, draft))
        return exercise(rows, shared_calls.read(host / shared_calls.FILE), closure=closure, roots={draft.root} if draft.kind != "skill" else {draft.root, *draft.functions})

    def of_program(self, beside: Any, runs: Iterable[str], bundle: Path | None, draft: Any) -> dict[str, dict[str, Any]]:
        """The first fact alone, of runs of a task's own program that entered the entry, by run: the files of each lie beside
        those of the run ``beside``. ``bundle``: the program's own, with the library it ran with."""
        from friday_agent.rows import read_rows

        def read(name: str) -> dict[str, Any]:
            host = Path(beside.host_dir).parent / name
            return self._exercise(read_rows(Path(beside.directory).parent / name, "record"), host, Path(bundle or host), draft)

        return {name: {"exercise": _fact(functools.partial(read, name))} for name in runs}

    def __call__(self, run: Any, bundle: Path, draft: Any, *, original: str | None, met: bool) -> dict[str, Any]:
        """The facts of ``run`` for the entry ``draft``. ``original``: the name of the original's run from the same start."""
        from friday_agent.rows import read_rows

        read, broken = _or_why(lambda: (Path(run.host_dir), read_rows(Path(run.directory), "record")))
        if broken is not None:
            return {"exercise": broken, "reference": broken, **({} if met else {"signature": broken})}
        host, rows = read
        told = {"exercise": _fact(lambda: self._exercise(rows, host, bundle, draft))}
        if original is None:
            told["reference"] = {"not_available": "no run of the original from this start is on file"}
        else:
            told["reference"] = {"run": original, **_fact(lambda: against(rows, states(read_rows(host, "host")), self._of_original(host.parent / original)))}
        if not met:
            told["signature"] = _fact(lambda: signature(rows))
        return told


def _or_why(read: Callable[[], Any]) -> tuple[Any, dict[str, Any] | None]:
    """What ``read`` gives, or why it gives nothing: a fact no record settles is a gap in the Host's record and no error of the gate."""
    try:
        return read(), None
    except Exception as failure:  # noqa: BLE001 - whatever a record lacks, the run stands as it was read
        return None, {"not_available": f"{type(failure).__name__}: {failure}"[:MOST]}


def _fact(read: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    told, broken = _or_why(read)
    return told if broken is None else broken
