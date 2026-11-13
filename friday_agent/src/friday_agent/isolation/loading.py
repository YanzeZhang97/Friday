"""A monitor from its source text, and the state it keeps within an episode.

:func:`load_monitor_function` runs the source through ASPIRE v1's restricted
executor -- the same validation a program gets -- with an empty tool registry,
and returns the function named ``monitor``. Running the source executes its
module-level code: that is the initialisation of a monitor, and for a run it
happens in the monitor worker, never in the process of the host.
"""

from __future__ import annotations

import ast
import inspect
import types
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from cap_harness.registry import ToolRegistry
from cap_harness.runtime import ProgramExecutor

ENTRY_POINT = "monitor"
ARGUMENTS = "public_observation, action_intent, public_receipt, short_term_state"
MISSING = f"the monitor source must define a function named {ENTRY_POINT} at its top level"


@dataclass
class ShortTermState:
    """State a monitor keeps within one episode: a bounded window and named values."""

    window_steps: int
    window: deque = field(init=False)
    values: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.window = deque(maxlen=self.window_steps)


def check_source(source: Any) -> None:
    """Refuse what is plainly not a monitor source, without running any of it."""
    if not isinstance(source, str) or not source.strip():
        raise ValueError("the monitor source must be a non-empty string")
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return  # upstream's validation says why when the source is loaded
    if not any(isinstance(node, ast.FunctionDef) and node.name == ENTRY_POINT for node in tree.body):
        raise ValueError(MISSING)


def load_monitor_function(source: Any) -> types.FunctionType:
    """Run ``source`` and return its function ``monitor``; raise ``ValueError`` when it has none."""
    check_source(source)
    outcome = ProgramExecutor(ToolRegistry()).execute_program(f"{source}\nresult = {ENTRY_POINT}\n")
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
