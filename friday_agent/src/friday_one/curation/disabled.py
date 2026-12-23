"""What a function returns once the Host has disabled its entry, and from which declaration (Friday 1.0.1, register N-72).

A run with an entry disabled is a run of one program, and the value the disabled function returns is a line of it. The first
not-ok value is declared in one of two places: with the code, by an edit or a repair (a version keeps it), or in the entry's
documentation, which changes without a new version. Which of them counts is the option ``curator.disabled_value``:

* ``declared`` (1.0): the one declared with the code. A version whose code declares none refuses the call, whatever is documented.
* ``documented``: that one first; where the code declares none, the documented one; a refusal where there is neither. So that no
  run stands for a body it did not run, a version then **keeps the body its runs with the entry disabled had, from the first on
  which something rests** (:func:`held`): its gates, the runs its regression owes and the runs of the later tasks' programs
  disable it to one and the same program. What is documented afterwards counts for the next version. Nothing rests on a run
  whose gate failed: the next gate of that version takes what is documented then.

A skill's ``execute`` returns ``failed`` whatever is declared: nothing here is asked of a skill.

Under both values a control stands for a later version only where the two disabled functions are one (:func:`shown`, read by
:func:`friday_one.curation.states.controls_stand`), and the record of a run with a function disabled says which it was:
``DISABLED_TO`` in a gate's ``sensitivity``, in each of a regression's ``controls`` and in a later task's run is
``{"returns": value, "declared_by": code | documentation}`` or ``{"raises": true}``. A regression that owed no such run,
because the earlier version's is one of the new version too, says it of itself: the new version rests on that run. A record of
a function without it was made by 1.0: what its code does not declare raised."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from typing import Any

from friday_one.curation.lift import Draft

DISABLED_TO = "disabled_to"
RAISES: dict[str, Any] = {"raises": True}
CODE, DOCUMENTATION = "code", "documentation"
RULE, DECLARED, DOCUMENTED = "disabled_value", "declared", "documented"  # the option's name on an experiment's ``rules``, and its values


def _told(values: Any, declared_by: str) -> dict[str, Any]:
    """The first of ``values`` with the keys of its mappings in order, as every file of the store has them: the value is written
    into a program, and the order in which a call named the keys is no other program."""
    return {"returns": json.loads(json.dumps(values[0], sort_keys=True)), "declared_by": declared_by}


def _settled(item: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """The runs with the entry disabled that an experiment rests on; none where its gate or its regression failed."""
    told, outcome = item.get("readings") or {}, str(item.get("outcome") or "")
    if item["kind"] in ("gate", "adoption"):
        run = told.get("sensitivity") or {}
        return [run] if run.get("met") is False and not outcome.startswith("failed") else []
    if item["kind"] == "regression":
        made = [run for run in told.get("controls") or () if run.get("met") is not None]
        return [] if outcome.startswith("failed") else made or ([told] if outcome == "passed" and "controls" not in told else [])
    return [told] if item["kind"] == "reliance" and outcome in ("met", "not_met") else []


def held(experiments: Iterable[Mapping[str, Any]], entry: str, version: str) -> dict[str, Any] | None:
    """What ``version`` returned in the runs with it disabled that something rests on; None where there is no such run."""
    for item in experiments:
        if item["entry"] == entry and item["version"] == version:
            for run in _settled(item):
                return dict(run.get(DISABLED_TO) or RAISES)
    return None


def documented(contract: Mapping[str, Any] | None) -> dict[str, Any]:
    """What the documentation alone gives a function."""
    values = list(((contract or {}).get("returns") or {}).get("not_ok") or ())
    return _told(values, DOCUMENTATION) if values else dict(RAISES)


def value(draft: Draft, contract: Mapping[str, Any] | None = None, kept: Mapping[str, Any] | None = None, *, rule: str = DECLARED) -> dict[str, Any]:
    """What the function ``draft`` returns in the runs the Host makes with it disabled. ``contract``: its entry's documentation
    now; ``kept``: what its version is :func:`held` to; ``rule``: the campaign's ``curator.disabled_value``."""
    if own := list((draft.returns or {}).get("not_ok") or ()):
        return _told(own, CODE)
    if rule != DOCUMENTED:
        return dict(RAISES)
    return dict(kept) if kept is not None else documented(contract)


def in_force(store: Any, entry: str, version: str, draft: Draft, *, rule: str = DECLARED) -> dict[str, Any] | None:
    """:func:`value` of a version as its store stands now: what its next run with it disabled returns; None of a skill."""
    if draft.kind == "skill":
        return None
    return value(draft, store.entry(entry).get("contract"), held(store.experiments(), entry, version), rule=rule)


def shown(store: Any, entry: str, version: str, draft: Draft, *, rule: str = DECLARED, experiments: Iterable[Mapping[str, Any]] | None = None) -> dict[str, Any] | None:
    """What the version's runs with it disabled returned, and where none stands what the next one would; None of a skill. It differs
    from :func:`in_force` only in a store carried in from a campaign under the other rule."""
    if draft.kind == "skill":
        return None
    kept = held(store.experiments() if experiments is None else experiments, entry, version)
    return kept if kept is not None and not (draft.returns or {}).get("not_ok") else value(draft, store.entry(entry).get("contract"), rule=rule)


def rule_of(experiments: Iterable[Mapping[str, Any]], entry: str, version: str) -> str:
    """The rule the campaign of these experiments ran under, as those of the version say (their ``rules``), so that every reader of a
    store sees it: what they do not say is 1.0's."""
    told = (((item.get("readings") or {}).get("rules") or {}).get(RULE) for item in experiments if item["entry"] == entry and item["version"] == version)
    return next((one for one in told if one is not None), DECLARED)
