"""Monitors from source text.

An offline role hands over a monitor as text. :func:`load_monitor` runs that
text through ASPIRE v1's restricted executor -- the same validation a program
gets -- with an empty tool registry: a monitor judges from the public inputs
its declaration names and from its short-term state, and has no tool of the
program. The executor's builtins, its data constructors and ``math`` are all
the names it is given.

The loaded monitor carries its source, so that its code can be versioned
(:mod:`friday_agent.versions`). Module-level names of a source live as long as
the loaded object; :meth:`LoadedMonitor.fresh` loads the source again, which
the gated adapter does at every reset, so that nothing a monitor keeps
outlives the episode.

The validation is upstream's and in-process. As upstream says of programs,
process isolation is still required for code that is not trusted.
"""

from __future__ import annotations

import ast
import inspect
import types
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from cap_harness.registry import ToolRegistry
from cap_harness.runtime import ProgramExecutor

from friday_agent.versions import text_hash

ENTRY_POINT = "monitor"
_ARGUMENTS = "public_observation, action_intent, public_receipt, short_term_state"


@dataclass(frozen=True)
class LoadedMonitor:
    """A monitor function together with the source it was loaded from."""

    source: str
    code_hash: str
    function: Callable[..., Mapping[str, Any]] = field(repr=False, compare=False)

    def __call__(
        self, public_observation: dict, action_intent: dict, public_receipt: dict, short_term_state: Any
    ) -> Mapping[str, Any]:
        return self.function(public_observation, action_intent, public_receipt, short_term_state)

    def fresh(self) -> LoadedMonitor:
        """The same source loaded again: same code, nothing kept from earlier calls."""
        return load_monitor(self.source)


def load_monitor(source: str) -> LoadedMonitor:
    """Load the function named ``monitor`` from ``source``; raise ``ValueError`` when there is none."""
    if not isinstance(source, str) or not source.strip():
        raise ValueError("the monitor source must be a non-empty string")
    try:
        tree: ast.Module | None = ast.parse(source)
    except SyntaxError:
        tree = None  # upstream's validation says why, below
    missing = f"the monitor source must define a function named {ENTRY_POINT} at its top level"
    if tree is not None and not any(
        isinstance(node, ast.FunctionDef) and node.name == ENTRY_POINT for node in tree.body
    ):
        raise ValueError(missing)
    outcome = ProgramExecutor(ToolRegistry()).execute_program(f"{source}\nresult = {ENTRY_POINT}\n")
    if not outcome.ok:
        reason = outcome.error.message if outcome.error is not None else "no result"
        raise ValueError(f"the monitor source was refused: {reason}")
    function = outcome.result
    if not isinstance(function, types.FunctionType):
        raise ValueError(missing)
    try:
        inspect.signature(function).bind(None, None, None, None)
    except TypeError:
        raise ValueError(f"{ENTRY_POINT} must accept four positional arguments: {_ARGUMENTS}") from None
    return LoadedMonitor(source=source, code_hash=text_hash(source), function=function)
