"""A monitor from its source text, and the state it keeps within an episode.

:func:`load_monitor_function` runs the source through ASPIRE v1's restricted
executor -- the same validation a program gets -- with an empty tool registry,
and returns the function named ``monitor``. Running the source executes its
module-level code: that is the initialisation of a monitor, and for a run it
happens in the monitor worker, never in the process of the host.

The executor gives a source a fixed set of names and nothing else
(:func:`executor_names`, read from upstream itself). A monitor that reads
another name would load and then fail at every call, so :func:`check_source`
refuses it before anything runs and says which names (:func:`undefined_names`).

Framework 0.46.0 (the user's instruction of 2026-12-07, PROJECT.md D117:
"Enable `isinstance` in the restricted runtime used by Actor programs and
shared library code."): Friday gives every source one name more than
upstream does (:data:`ADDED_NAMES`). Upstream's executor is not changed and
nothing of ASPIRE is written: :class:`Executor` is upstream's executor whose
namespace of public tools also holds the added names, so a source reads them
as it reads a tool or a data class. A program, the library code that is
loaded with it and a monitor are run by this one executor and are checked
against this one list (:func:`executor_names`), so what is said to be given
is what is given.
"""

from __future__ import annotations

import ast
import inspect
import symtable
import types
from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from cap_harness import runtime as upstream_runtime
from cap_harness.registry import ToolRegistry
from cap_harness.runtime import ProgramExecutor

# The names Friday adds to what upstream's executor gives a source (framework 0.46.0). `isinstance` tests what a value is and
# reaches nothing a source does not hold already: a source cannot define a class, and no name that begins with an underscore
# can be read. A bundle that was frozen under an earlier framework runs from the tree of that framework and is not given it.
ADDED_NAMES: Mapping[str, Any] = types.MappingProxyType({"isinstance": isinstance})

ENTRY_POINT = "monitor"
ARGUMENTS = "public_observation, action_intent, public_receipt, short_term_state"
MISSING = f"the monitor source must define a function named {ENTRY_POINT} at its top level"
SOURCE_FILE = "<generated-program>"  # the file name upstream's executor compiles a source under
ERROR_TEXT = 300


@dataclass
class ShortTermState:
    """State a monitor keeps within one episode: a bounded window and named values."""

    window_steps: int
    window: deque = field(init=False)
    values: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.window = deque(maxlen=self.window_steps)


class Executor(ProgramExecutor):
    """Upstream's executor, giving a source the names of :data:`ADDED_NAMES` beside its tools (framework 0.46.0).

    Upstream builds the names of a source from its built-in names, its data
    classes and the namespace of the public tools; the added names are put
    into that namespace as they are, with no wrapper, so a call of one is no
    tool call and leaves no row in a record. Everything else is upstream's
    code, unchanged.
    """

    def public_namespace(self) -> Mapping[str, object]:
        return types.MappingProxyType({**ADDED_NAMES, **super().public_namespace()})


def executor_names() -> dict[str, tuple[str, ...]]:
    """The names the restricted executor gives every source: upstream's, read from upstream itself, and the ones Friday adds.

    ``builtins``: the built-in names (upstream's and :data:`ADDED_NAMES`);
    ``added``: those of them that Friday adds; ``constructors``: upstream's
    data classes; ``imports``: the modules a source may import; ``refused``:
    the kinds of statement its validation refuses, by the name of their
    syntax node. A program is given its tools on top of these; a monitor is
    given nothing more.
    """
    return {
        "builtins": tuple(sorted({*(name for name in upstream_runtime._SAFE_BUILTINS if not name.startswith("_")), *ADDED_NAMES})),
        "added": tuple(sorted(ADDED_NAMES)),
        "constructors": tuple(sorted(upstream_runtime._SAFE_CONSTRUCTORS)),
        "imports": tuple(sorted(upstream_runtime.ALLOWED_IMPORTS)),
        "refused": tuple(sorted(node.__name__ for node in upstream_runtime._ProgramValidator._forbidden_nodes)),
    }


def undefined_names(source: str, provided: Iterable[str]) -> tuple[str, ...]:
    """The names ``source`` reads that neither it nor ``provided`` binds, sorted.

    In the executor's language a name is bound by the source itself (an
    assignment, a ``def``, a parameter, an ``import``, a loop or handler
    target) or it is given; nothing can add one while the source runs. A name
    that is read and is neither raises ``NameError`` wherever it is reached.
    Nothing of the source is executed. ``SyntaxError`` when it is not Python.
    """
    given = frozenset(provided)
    module = symtable.symtable(source, SOURCE_FILE, "exec")
    bound = {
        symbol.get_name()
        for symbol in module.get_symbols()
        if symbol.is_assigned() or symbol.is_imported() or symbol.is_namespace()
    }
    missing: set[str] = set()

    def visit(table: symtable.SymbolTable, top: bool) -> None:
        for symbol in table.get_symbols():
            # Inside a function a name that is neither local nor of an enclosing function is global.
            if symbol.is_referenced() and (top or symbol.is_global()):
                name = symbol.get_name()
                if name not in bound and name not in given:
                    missing.add(name)
        for child in table.get_children():
            visit(child, False)

    visit(module, True)
    return tuple(sorted(missing))


def check_source(source: Any) -> None:
    """Refuse what cannot be a working monitor source, without running any of it."""
    if not isinstance(source, str) or not source.strip():
        raise ValueError("the monitor source must be a non-empty string")
    try:
        tree = ast.parse(source)
        names = executor_names()
        missing = undefined_names(source, (*names["builtins"], *names["constructors"]))
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return  # upstream's validation says why when the source is loaded
    if not any(isinstance(node, ast.FunctionDef) and node.name == ENTRY_POINT for node in tree.body):
        raise ValueError(MISSING)
    if missing:
        raise ValueError(
            f"the monitor source reads names that nothing gives it: {', '.join(missing)}. "
            f"A monitor has the names it defines, `import math`, and these: {', '.join(names['builtins'])}"
        )


def describe_error(error: BaseException) -> dict[str, Any]:
    """What is told of an exception a monitor raised: its class, one line of its text, its line in the source.

    The text is the monitor's own (or Python's about the monitor's code). It is
    cut to one printable line so that it cannot be taken for rows of a record.
    """
    text = " ".join(str(error).split())
    text = "".join(character if character.isprintable() else "?" for character in text)[:ERROR_TEXT]
    line = None
    trace = error.__traceback__
    while trace is not None:
        if trace.tb_frame.f_code.co_filename == SOURCE_FILE:
            line = trace.tb_lineno
        trace = trace.tb_next
    return {"type": type(error).__name__, "message": text, "line": line}


def load_monitor_function(source: Any) -> types.FunctionType:
    """Run ``source`` and return its function ``monitor``; raise ``ValueError`` when it has none."""
    check_source(source)
    outcome = Executor(ToolRegistry()).execute_program(f"{source}\nresult = {ENTRY_POINT}\n")
    if not outcome.ok:
        reason = outcome.error.message if outcome.error is not None else "no result"
        raise ValueError(f"the monitor source was refused: {reason}")
    function = outcome.result
    if not isinstance(function, types.FunctionType):
        raise ValueError(MISSING)
    try:
        inspect.signature(function).bind(None, None, None, None)
    except TypeError:
        raise ValueError(f"{ENTRY_POINT} must accept four positional arguments: {ARGUMENTS}") from None
    return function
