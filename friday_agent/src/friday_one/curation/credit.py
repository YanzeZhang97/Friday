"""What a run of a copy may be counted for: whether the entry carried its operation out there, or only answered a call (Friday 1.0.1).

In 1.0 a run counts for an entry when the entry's function was entered. An entry that was made more general may keep a
branch that answers the call its source program made before, and the copy of that program then enters it at every start
and moves nothing. ``curator.credit: exercised`` tells the two apart, from the facts the Host keeps of every counted run
(:mod:`friday_one.curation.run_facts`), with no episode and no threshold:

* a run is **acting** when the entry issued a tool call in it, and **answering** when it returned without one;
* an experiment **only answered** when all its counted runs are answering while a run of another experiment of the same version acts.
  So an entry that never issues a tool call, a pure computation, has one kind of run, and for it nothing changes.

An experiment that only answered keeps its outcome: its gate passed what it tested, and the passed gate of a source copy still
publishes. What it is not counted for: its task is none of the tasks a component is verified in, unless another passed
experiment there acted; and its steps are not among the steps the label counts. The same holds of a later task's own
program (the independent route), by the facts kept with the run in which that program ran with the entry disabled.
A skill is not read here: it is counted by its planner's selection, its execution and its confirmed effects.

**The rule is on the record.** The gate writes the option on each experiment (``readings.rules.credit``) where it is not at its
default, and this module reads it there and nowhere else: whoever derives a state from a store, in a round or offline,
derives the one its campaign counted. Where a fact is not on record nothing is claimed, and the run counts as in 1.0.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from friday_one.curation import run_facts, source_copy

ROOT, EXERCISED = "root", "exercised"  # the values of ``curator.credit``
KINDS = ("gate", "adoption", "reliance")
ONLY_ANSWERED = "answered_only"  # a code of :data:`friday_one.curation.states.REASONS`


@dataclasses.dataclass(frozen=True)
class Credit:
    """What the experiments of one version say of its runs; empty where none was made under ``exercised``."""

    on: bool = False
    silent: frozenset[str] = frozenset()  # the experiments that only answered
    runs: frozenset[str] = frozenset()  # their runs
    barred: frozenset[str] = frozenset()  # the tasks whose own program only answered, in every control on record there
    old_call: bool | None = None  # False: its source gate passed with an adapted copy, and no run of it is counted for the call the entry was lifted with; None: nothing is claimed
    tasks: Mapping[str, Mapping[str, Any]] = dataclasses.field(default_factory=dict)  # task -> {acting (None: not known), entered (names), of}, of the experiments that did not only answer


NOTHING = Credit()


def rule(value: str) -> dict[str, str]:
    """What the record of an experiment says of the option: nothing at the default."""
    return {} if value == ROOT else {"credit": value}


def _exercised(item: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """What of the entry ran in each counted run of an experiment, as far as the record says."""
    return [facts.get("exercise") or {} for facts in ((item.get("readings") or {}).get(run_facts.KEY) or {}).values()]


def _acting(item: Mapping[str, Any]) -> bool | None:
    """Whether a run of the experiment acts; None where none is known to and not every run is known not to."""
    tools = [told.get("tools") for told in _exercised(item)]
    return True if any(tools) else False if tools and all(one == {} for one in tools) else None


def read(experiments: Iterable[Mapping[str, Any]], entry: str, version: str) -> Credit:
    experiments = list(experiments)
    old_call = None if source_copy.stands(experiments, lambda _version: None, entry, version) is None else False
    mine = [item for item in experiments if item["kind"] in KINDS and item["entry"] == entry and item["version"] == version
            and ((item.get("readings") or {}).get("rules") or {}).get("credit") == EXERCISED]
    if not mine:
        return NOTHING if old_call is None else dataclasses.replace(NOTHING, old_call=old_call)
    acts = {item["id"]: _acting(item) for item in mine}
    silent = {name for name, acted in acts.items() if acted is False} if any(acts.values()) else set()
    controls = [item for item in mine if item["kind"] == "reliance"]
    tasks: dict[str, dict[str, Any]] = {}
    for item in mine:
        if item["id"] in silent or not _exercised(item):
            continue
        told = tasks.setdefault(str(item["task"]), {"acting": acts[item["id"]], "entered": set(), "of": 0})
        told["acting"] = told["acting"] or acts[item["id"]]
        for exercise in _exercised(item):
            told["entered"] |= set(exercise.get("functions") or ())
            told["of"] = max(told["of"], int(exercise.get("of") or 0))
    return Credit(on=True, old_call=old_call, silent=frozenset(silent), runs=frozenset(run for item in mine if item["id"] in silent for run in item["readings"][run_facts.KEY]), tasks=tasks,
                  barred=frozenset({item["task"] for item in controls if item["id"] in silent} - {item["task"] for item in controls if item["id"] not in silent}))


def words(credit: Credit, tasks: Sequence[str]) -> str:
    """What the label of a verified component adds under ``exercised``: in how many of its tasks the entry acted, and how many
    of its functions ran in every one of them. Nothing where the record does not say."""
    known = [credit.tasks[task] for task in tasks if task in credit.tasks]
    if not credit.on or not known or len(known) != len(tasks) or any(item["acting"] is None or not item["of"] for item in known):
        return ""
    shared = set.intersection(*[set(item["entered"]) for item in known])
    return f" · acted in {sum(1 for item in known if item['acting'])} of its {len(known)} tasks, {len(shared)} of its {max(item['of'] for item in known)} functions ran in each"
