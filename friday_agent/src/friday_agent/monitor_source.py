"""Monitors from source text.

An offline role hands over a monitor as text. For a run it is declared with
:func:`declare_monitor`: the text and its hash, and nothing of it is executed
in the process of the host. The run entry has the monitor worker load it
(:mod:`friday_agent.isolation.loading`): upstream's restricted executor --
the same validation a program gets -- with an empty tool registry. A monitor
judges from the public inputs its declaration names and from its short-term
state, and has no tool of the program; the executor's builtins, its data
constructors and ``math`` are all the names it is given.

:func:`load_monitor` loads a monitor in the calling process. Loading runs the
module-level code of the source, so this is for the worker and for tests of
trusted sources; the run entry refuses a monitor that was loaded this way.
:meth:`LoadedMonitor.fresh` loads the source again, so that nothing a monitor
keeps outlives an episode.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from friday_agent.isolation.loading import ARGUMENTS, ENTRY_POINT, check_source, load_monitor_function
from friday_agent.versions import text_hash

__all__ = ["ARGUMENTS", "ENTRY_POINT", "LoadedMonitor", "MonitorSource", "declare_monitor", "load_monitor"]


@dataclass(frozen=True)
class MonitorSource:
    """A monitor known by its source text only. It is loaded and called in the monitor worker of a run."""

    source: str
    code_hash: str

    def __call__(self, *arguments: Any) -> Mapping[str, Any]:
        raise RuntimeError("a monitor declared by its source runs in the monitor worker of a run, not here")


def declare_monitor(source: str) -> MonitorSource:
    """Declare a monitor by its source. Nothing of the source is executed.

    ``ValueError`` for what cannot be a working monitor source: not a text,
    blank, no top-level function named ``monitor``, or a source that reads a
    name which it does not bind and the executor does not give (the message
    names them). Whether the source is accepted by upstream's validation is
    known when the monitor worker of a run loads it.
    """
    check_source(source)
    return MonitorSource(source=source, code_hash=text_hash(source))


@dataclass(frozen=True)
class LoadedMonitor:
    """A monitor function together with the source it was loaded from, in this process."""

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
    """Load the function named ``monitor`` from ``source`` in this process; ``ValueError`` when there is none."""
    function = load_monitor_function(source)
    return LoadedMonitor(source=source, code_hash=text_hash(source), function=function)
