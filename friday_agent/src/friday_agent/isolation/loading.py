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

Framework 1.0.1 (an integrity correction): upstream's validation refuses the
names and attributes a source writes that begin with an underscore, where they
stand as a name or an attribute. Three ways of writing one did not: a field of
a format text (``"{0.__globals__}".format(f)``), a keyword of a class pattern
(``case Exception(__traceback__=t)``), and the attributes under which Python
gives the frame of running code without an underscore (``g.gi_frame.f_back``).
Each led from a program to the process that runs it. :func:`check_tree` is
upstream's validation and refuses these too (:class:`SourceValidator`), by what
a construct can do and not by how its text looks: a format text is let through
only where it is written out and takes what it is given as it is.
"""

from __future__ import annotations

import ast
import inspect
import string
import symtable
import types
from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from cap_harness import runtime as upstream_runtime
from cap_harness.errors import ErrorCode
from cap_harness.registry import ToolRegistry
from cap_harness.runtime import ProgramExecutionResult, ProgramExecutor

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


# ---------------------------------------------------------------- what a source may not say (framework 1.0.1)
_INTERPRETER_TYPES = (types.FrameType, types.CodeType, types.TracebackType, types.GeneratorType, types.CoroutineType, types.AsyncGeneratorType, types.CellType)
# The attributes of these types whose name has no underscore in front (`gi_frame`, `f_back`, `f_globals`, `tb_frame`, ...), as this interpreter has them.
INTERPRETER_ATTRIBUTES = frozenset(
    name for kind in _INTERPRETER_TYPES for name, value in vars(kind).items()
    if not name.startswith("_") and isinstance(value, types.GetSetDescriptorType | types.MemberDescriptorType)
)
FORMAT_ATTRIBUTES = frozenset({"format", "format_map"})
PRIVATE_REFUSED = "private and dunder attribute access is not allowed"  # upstream's words for the same
FORMAT_REFUSED = "`.{name}` is allowed only on a text written out at that place whose fields take no attribute and no index (`{{0.x}}`, `{{0[x]}}`); an f-string says the same"
INTERPRETER_REFUSED = "the attribute `{name}` is not allowed: it leads to the interpreter that runs the source"


def takes_values_whole(template: str) -> bool:
    """Whether every field of a format text gives what it is handed as it is: no attribute and no index of it, neither in a
    field nor in a field inside the specification of another. False for a text that is no format text."""
    try:
        return all(name is None or ("." not in name and "[" not in name and takes_values_whole(spec or "")) for _text, name, spec, _conversion in string.Formatter().parse(template))
    except ValueError:
        return False


def is_plain_format(node: ast.Attribute) -> bool:
    """Whether ``.format`` or ``.format_map`` is taken of a text written out there that takes its values whole."""
    return isinstance(node.value, ast.Constant) and isinstance(node.value.value, str) and takes_values_whole(node.value.value)


class SourceValidator(upstream_runtime._ProgramValidator):
    """Upstream's validation of a source, and what an attribute may be named by without being one in its eyes.

    An attribute is reached by a name in the source (upstream refuses the private ones), by a name inside a format text,
    and by a keyword of a class pattern. There is no other way in this language: it has no ``getattr``, no ``eval``, no
    ``class``, and a conversion with ``%`` or an f-string takes values whole or holds an expression, which is checked as one.
    """

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in FORMAT_ATTRIBUTES and not is_plain_format(node):
            raise ValueError(FORMAT_REFUSED.format(name=node.attr))
        if node.attr in INTERPRETER_ATTRIBUTES:
            raise ValueError(INTERPRETER_REFUSED.format(name=node.attr))
        super().visit_Attribute(node)

    def visit_MatchClass(self, node: ast.MatchClass) -> None:
        for name in node.kwd_attrs:
            if name.startswith("_"):
                raise ValueError(PRIVATE_REFUSED)
            if name in FORMAT_ATTRIBUTES:
                raise ValueError(FORMAT_REFUSED.format(name=name))
            if name in INTERPRETER_ATTRIBUTES:
                raise ValueError(INTERPRETER_REFUSED.format(name=name))
        self.generic_visit(node)


def check_tree(tree: ast.AST) -> None:
    """Raise ``ValueError`` when a parsed source is not what a program, its library or a monitor may be. Nothing of it runs.

    What a check on the Host asks before a source is taken and what :class:`Executor` asks before it runs one is this one."""
    SourceValidator().visit(tree)


class Executor(ProgramExecutor):
    """Upstream's executor, giving a source the names of :data:`ADDED_NAMES` beside its tools (framework 0.46.0).

    Upstream builds the names of a source from its built-in names, its data
    classes and the namespace of the public tools; the added names are put
    into that namespace as they are, with no wrapper, so a call of one is no
    tool call and leaves no row in a record. A source :func:`check_tree`
    refuses is not run (framework 1.0.1); the refusal has upstream's form.
    Everything else is upstream's code, unchanged.
    """

    def public_namespace(self) -> Mapping[str, object]:
        return types.MappingProxyType({**ADDED_NAMES, **super().public_namespace()})

    def execute_program(self, code: str) -> ProgramExecutionResult:
        if isinstance(code, str) and code.strip():
            try:
                check_tree(ast.parse(code, mode="exec"))
            except (SyntaxError, ValueError) as error:
                self._calls = []
                return self._failure(ErrorCode.INVALID_REQUEST, f"program rejected: {error}")
        return super().execute_program(code)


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
