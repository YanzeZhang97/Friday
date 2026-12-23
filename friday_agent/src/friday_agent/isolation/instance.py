"""What an instance of a shared skill reads, predicts and records, inside the worker (framework 1.0.1).

A shared skill may be a schema: its functions read and predict facts under names of its own, its *ports*, and read
values a task may set, its *parameters* (:mod:`friday_agent.skill_instance`, which says what a schema and a task's
reference to it must be, and calls the functions below as its own). A task's declaration wires each port to one of its
facts; the entry of the declaration that runs holds that as ``wired``: ``{"ports": {port: fact}, "parameters":
{name: value}}``.

This is the part of that meaning the planner needs while an episode runs. It stands in the package that is mounted
into the worker because nothing else of Friday is there; the Host calls the same functions, so an instance means one
thing. Pure functions of plain values: nothing here reads a file or calls a function of a program. A skill without
``wired`` never reaches them.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from typing import Any

WIRED, PORTS, PARAMETERS = "wired", "ports", "parameters"
PARAMETER_SOURCE = "parameter"  # the `source` of a parameter in a view, beside the planner's `observed` and `predicted`


def read_wired(entry: Any, where: str) -> dict[str, Any] | None:
    """The instance a skill of the composed program was declared with, checked; None for a skill that is no instance.
    ``ValueError`` says what is wrong."""
    if entry is None:
        return None
    ports, parameters = (entry.get(PORTS), entry.get(PARAMETERS)) if isinstance(entry, Mapping) and set(entry) == {PORTS, PARAMETERS} else (None, None)
    if not isinstance(ports, Mapping) or not isinstance(parameters, Mapping) or not all(type(name) is str and name for name in (*ports, *ports.values(), *parameters)):
        raise ValueError(f"skill model: {where} is `{{\"{PORTS}\": {{port: fact}}, \"{PARAMETERS}\": {{name: value}}}}`")
    if len(set(ports.values())) != len(ports) or set(ports) & set(parameters):
        raise ValueError(f"skill model: {where} wires each port to a fact of its own, and a name is a port or a parameter")
    return {PORTS: dict(ports), PARAMETERS: copy.deepcopy(dict(parameters))}


def view(records: Mapping[str, Mapping[str, Any]], instance: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    """The records the functions of an instance read: each port with the record of the task's fact it is wired to
    (the record itself: known, where it came from, its value and evidence), when that fact is known; each parameter
    as a known value. Nothing else."""
    seen: dict[str, Mapping[str, Any]] = {port: records[fact] for port, fact in instance[PORTS].items() if fact in records}
    for name, value in instance[PARAMETERS].items():
        seen[name] = {"value": copy.deepcopy(value), "source": PARAMETER_SOURCE, "evidence": "a parameter of the skill", "by": None}
    return seen


def predicted(told_: Mapping[str, Any], instance: Mapping[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """What an instance's prediction says of the task's facts: each port's content under the fact it is wired to.
    A name that is no port is not passed on and is told as a problem."""
    facts: dict[str, Any] = {}
    problems: list[str] = []
    for name, content in told_.items():
        if name in instance[PORTS]:
            facts[instance[PORTS][name]] = content
        else:
            problems.append(f"`{name}` is no port of the skill" if isinstance(name, str) else "a fact without a name")
    return facts, problems


def reads(told_: Sequence[Mapping[str, Any]], instance: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The facts of the task a function of an instance read, from the names it read in its view: a port becomes the
    fact it is wired to (``port`` keeps the name it was read by); a parameter is no fact and is left out; a name that
    is neither was unknown to it and stays as it was read."""
    seen = []
    for item in told_:
        name = item.get("fact")
        if name in instance[PARAMETERS]:
            continue
        seen.append({**item, "fact": instance[PORTS][name], "port": name} if name in instance[PORTS] else dict(item))
    return seen


def recorded(binding: Mapping[str, Any], instance: Mapping[str, Any]) -> dict[str, Any]:
    """The binding of a step of an instance as it is run and recorded: the generator's ``roles`` and ``parameters``,
    the instance's values among the ``parameters``, and ``ports``, its wiring."""
    return {**binding, PARAMETERS: {**copy.deepcopy(dict(instance[PARAMETERS])), **dict(binding.get(PARAMETERS) or {})}, PORTS: dict(instance[PORTS])}


def given(binding: Mapping[str, Any], instance: Mapping[str, Any]) -> dict[str, Any]:
    """The binding the functions of an instance are called with: the one its generator made, from the recorded one
    (:func:`recorded`, undone). They read a parameter of the skill as they read a fact, by its name, so a generator
    that compares its candidates with the steps of the episode finds them as it wrote them."""
    told = {key: value for key, value in binding.items() if key != PORTS}
    return {**told, PARAMETERS: {name: value for name, value in dict(binding.get(PARAMETERS) or {}).items() if name not in instance[PARAMETERS]}}


__all__ = ["PARAMETERS", "PARAMETER_SOURCE", "PORTS", "WIRED", "given", "predicted", "read_wired", "reads", "recorded", "view"]
