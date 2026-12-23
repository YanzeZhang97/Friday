"""What a session is told of the copies of one gate: every copy by itself, whatever task it is of (Friday 1.0.1).

A gate runs several copies in one call: the mechanical copy of the entry's source program, and copies the session adapted,
of other tasks or of the same one. Each is an experiment of its own. The gate collected what it tells of them by task
alone, so of two copies of one task only the later one was told: the failure of a source copy was on the Host's record,
and the session read that the task had passed.

:class:`CopiesTold` keeps one report a copy. ``by_task`` stays what a session reads: a task with one copy in the call has
its report, word for word as before; a task with several has ``{"copies": [...]}``, one report a copy in the order they
ran, each with its copy, its kind and its experiment. Nothing else is said of a copy than the gate says of a single one:
of held-back starts the counts, and no start, no run and no reading of one.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any

SOURCE = "source copy"  # the mechanical copy of the program the entry was lifted from: its gate decides the publication
ADAPTED = "adapted copy"  # a copy a session wrote
SOURCE_ADAPTED = "source copy (adapted)"  # one that stands in the place of the source program's own copy (:mod:`friday_one.curation.source_copy`)


def kind_of(subject: Any) -> str:
    return ADAPTED if not subject.source else SOURCE if getattr(subject, "in_place", None) is None else SOURCE_ADAPTED


class CopiesTold:
    """The reports of one call, a copy each, in the order they are put."""

    def __init__(self, subjects: Iterable[Any] = (), *, settled: Callable[[dict[str, Any]], None] | None = None) -> None:
        """``subjects``: the copies of the call; ``settled``: told each report as it is put, in the form the whole answer has it."""
        tasks = [item.task for item in subjects]
        self._several = {task for task in tasks if tasks.count(task) > 1}
        self._named = False  # whether every report of the call says its copy and kind: where an adapted copy is the source copy
        self._settled = settled
        self._reports: list[tuple[str, dict[str, Any], dict[str, Any]]] = []

    def put(self, subject: Any, report: Mapping[str, Any], *, experiment: str | None = None) -> None:
        """What is told of ``subject`` (:class:`friday_one.curation.gate.Subject`); ``experiment``: the one that ran it, where there is one."""
        named = {"copy": subject.copy_id, "kind": kind_of(subject), **({"experiment": experiment} if experiment else {})}
        self._named = self._named or getattr(subject, "in_place", None) is not None
        self._reports.append((subject.task, named, dict(report)))
        if self._settled is not None:
            self._settled(self._told(self._reports[-1:]))

    def __bool__(self) -> bool:
        return bool(self._reports)

    def by_task(self) -> dict[str, Any]:
        """Task -> its report, or ``{"copies": [...]}`` for a task with several copies in the call."""
        return self._told(self._reports)

    def _told(self, reports: Iterable[tuple[str, dict[str, Any], dict[str, Any]]]) -> dict[str, Any]:
        tasks: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = {}
        for task, named, report in reports:
            tasks.setdefault(task, []).append((named, report))
        return {task: found[0][1] if len(found) == 1 and task not in self._several and not self._named else {"copies": [{**named, **report} for named, report in found]} for task, found in tasks.items()}


def joined(parts: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Several of the reports :class:`CopiesTold` told one by one, in the form it gives them together."""
    told: dict[str, Any] = {}
    for part in parts:
        for task, report in part.items():
            told[task] = {"copies": [*told[task]["copies"], *report["copies"]]} if task in told and "copies" in told[task] else report
    return told


def label_of(subject: Any, subjects: Iterable[Any]) -> str:
    """How a finding names a copy of the call: by its task, and by its id too where the call has another copy of that task."""
    several = sum(1 for item in subjects if item.task == subject.task) > 1
    return f"copy {subject.copy_id} of {subject.task}" if several else f"copy of {subject.task}"
