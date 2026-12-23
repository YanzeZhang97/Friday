"""From an episode of Friday 1.0 to a run of the ledger: :func:`run_input` makes a :class:`~friday_one.curation.ledger.RunInput`
of a :class:`friday_one.episodes.Run` and its :class:`~friday_one.episodes.Verdict`, so that the machine calls
:func:`friday_one.curation.ledger.ingest_task` with ``(Run, Verdict, program_role)`` as they come.

What is taken from where:

- the records: ``Run.directory`` (public) and ``Run.host_dir`` (the host's, with ``shared_calls.jsonl``);
- the program, its own part, its declaration and its library package: where the plan in ``Run.summary`` names them
  (:meth:`RunInput.from_record`);
- the start: :func:`start_key` of ``Run.start`` (the task and the seed, or the registered case it started from);
- validity: the run's and the verdict's; the outcome: ``Verdict.completed`` and ``Verdict.principles``
  (``met`` / ``violated`` / ``undetermined``; the run met when it completed and every principle is ``met``);
- the purpose: ``Run.purpose`` (a Proposer trial is known by the task's ``proposer_trial_read`` events too).

The program role is the machine's to say (:data:`friday_one.curation.store.PROGRAM_ROLES`): ``own_development`` for
a practice run, ``own_frozen`` for a run of the task's frozen program, a copy's role for a gate's runs.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from . import ledger
from . import store as st


def start_key(start: Any) -> str | None:
    """The identity of a start for counting distinct starts: ``<task>/case:<label>:<case>`` when it started from a
    registered case (whose seed is the case's), else ``<task>/seed<seed>``."""
    if start is None:
        return None
    scene = getattr(start, "scene", None)
    if scene:
        label, case = scene
        return f"{start.task}/case:{label}:{case}"
    return f"{start.task}/seed{start.seed}"


def run_input(run: Any, verdict: Any | None, *, program_role: str, **more: Any) -> ledger.RunInput:
    """A :class:`ledger.RunInput` of an episode's ``Run`` and its ``Verdict`` (None: a run with no registered verdict,
    such as a practice run; its outcome is then read from the host's summary where it can be). ``more``: any other field
    of :class:`ledger.RunInput` (``experiment``, ``set``, ``disabled``, ``order``, ``library``, ...)."""
    if program_role not in st.PROGRAM_ROLES:
        raise st.StoreError([f"`{program_role}` is no program role: one of {', '.join(st.PROGRAM_ROLES)}"])
    principles = dict(verdict.principles) if verdict is not None and isinstance(verdict.principles, Mapping) else None
    valid = bool(run.valid) and (verdict is None or bool(verdict.valid))
    told = {"start": start_key(run.start), "valid": valid, "completed": None if verdict is None else verdict.completed, "principles": principles, "purpose": run.purpose}
    told.update(more)
    return ledger.RunInput.from_record(run.directory, run.host_dir, task=run.start.task, program_role=program_role, summary=run.summary, **told)


def ingest_task(store: st.Store, task: str, runs: Sequence[tuple[Any, Any, str]], **options: Any) -> dict[str, Any]:
    """:func:`ledger.ingest_task` over ``(Run, Verdict, program_role)`` triples (and :class:`ledger.RunInput` objects)."""
    return ledger.ingest_task(store, task, runs, **options)
