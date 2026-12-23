"""Why the working starts a copy did not keep were lost, beside the gate's readings of them (Friday 1.0.1, an option).

The gate tells a start as ``lost`` or ``entry_not_entered``; what ended the run, an exception among it, is shown by ``run``
when it is asked of that run. Under ``curator.failure_cause: told`` the answer of ``run_gate`` holds it too, for each copy
whose working starts were not all kept, under ``causes``: how the run ended, where it did not simply return, and the first
step whose execution was not done. Both are the values ``run`` shows of that run, taken from the same function
(``read(run)`` is that tool's own reading, with what it may not show left out), so the two cannot differ.

Bounded: runs of one cause are told once with their names (six runs that raise one exception are one failure), at most
:data:`MOST_CAUSES` causes a copy with the number of the rest, and no text of more than :data:`MOST_CHARS` characters.
Only the working starts are read, which a session may read in ``run`` as it is; ``final`` tells no cause.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Any

from friday_one.channel import Refusal

RUN, TOLD = "run", "told"  # the values of ``curator.failure_cause``
MOST_CAUSES, MOST_CHARS = 3, 600
CUT = " ... (cut; `run` shows it whole)"


def _bounded(value: Any) -> Any:
    if isinstance(value, str):
        return value if len(value) <= MOST_CHARS else value[:MOST_CHARS] + CUT
    if isinstance(value, Mapping):
        return {key: _bounded(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_bounded(item) for item in value]
    return value


def of_run(shown: Mapping[str, Any]) -> dict[str, Any]:
    """What of the ``steps`` of one run says why it was lost; nothing when it returned and every step was done."""
    ended = shown.get("ended") or {}
    plan = shown.get("plan")
    rows = plan.get("rows") or () if isinstance(plan, Mapping) else ()
    failed = next((row for row in rows if row.get("kind") == "step" and (row.get("execution") or {}).get("status") != "done"), None)
    return _bounded({**({"ended": ended} if ended.get("how") != "returned" or ended.get("error") else {}),
                     **({} if failed is None else {"step": {key: failed.get(key) for key in ("index", "skill", "execution")}})})


def with_causes(by_task: Mapping[str, Any], read: Callable[[str], Mapping[str, Any]], *, kept: dict[Any, Any]) -> dict[str, Any]:
    """The reports of a gate (:class:`friday_one.curation.copies_told.CopiesTold`) with the causes of each. ``kept``: the
    causes read already, by run: a part of an answer and the whole answer hold the same."""

    def cause(run: str) -> dict[str, Any]:
        if ("cause", run) not in kept:
            try:
                kept["cause", run] = of_run(read(run) or {})
            except Refusal:  # not a run this session may read: nothing is said of it
                kept["cause", run] = {}
        return kept["cause", run]

    def told(report: Mapping[str, Any]) -> dict[str, Any]:
        found: dict[str, dict[str, Any]] = {}
        for start in report.get("working") or ():
            for run in start["runs"] if start["reading"] != "preserved" else ():
                if of := cause(str(run)):
                    found.setdefault(json.dumps(of, sort_keys=True, default=str), {"runs": [], **of})["runs"].append(run)
        causes = list(found.values())
        return {**report, **({"causes": causes[:MOST_CAUSES]} if causes else {}), **({"more_causes": len(causes) - MOST_CAUSES} if len(causes) > MOST_CAUSES else {})}

    return {task: {"copies": [told(item) for item in report["copies"]]} if "copies" in report else told(report) for task, report in by_task.items()}
