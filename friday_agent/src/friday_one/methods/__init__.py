"""The methodological options of a campaign (Friday 1.0.1).

A ``campaign.json`` may hold one more section, ``methods``: an object ``{"<track>.<name>": value}``. Every option is
declared once, in the module of the track that owns it (``friday_one/methods/<track>.py``, a list ``OPTIONS`` of
:class:`Option`), with a default that reproduces Friday 1.0 as it was registered for the five-task campaign. So a
campaign that names no option runs the 1.0 method; a key no module declares, or a value an option does not allow, is
refused when the campaign is read (:func:`problems`, called by :func:`friday_one.config.problems`).

What is an option and what is not:

* ``method``: an alternative in how a role learns, decides or is told (an evidence rule, a selection policy, a planner
  score, an adaptive allocation). Default: the 1.0 rule.
* ``conditions``: a change of the experimental conditions (a budget, an allowance, an added opportunity, which records
  count as admissible evidence). Default: the 1.0 registered value.
* ``evaluator``: which candidate evaluation version an *offline* reassessment reads. The version a campaign is judged
  by stays ``evaluation_version`` of its campaign.json; no option changes it.

The first two overlap: an evidence rule is a ``method``, and which records count as admissible evidence is one of the ``conditions``; a
selection policy can cost an episode. An option has one class, and where both hold it is ``method`` and bears ``conditions`` beside it
(``also_changes``), by one rule. An option of the class ``method`` bears ``conditions`` when, by its own text, a value of it

(a) adds or spares episodes, repairs, turns or the use of an allowance, or moves a stop rule; or
(b) changes which records count: as evidence for a decision of the Host (an acceptance, a verification, a counterexample, a conflict, a
    status), or among those a planner weighs when it chooses a step. How a planner weighs the same records (a scope, a score, a risk) is
    the method alone.

A correction of a defect and an engineering change that keeps the method (speed, recovery, accounting, reporting) are
**not** options: they are always on, and the change log names them. An option is read where it acts, through
:func:`value`, and its effective value is part of a campaign's registration (:func:`effective`).

An option may hold a value its track proposes (``recommended``). That word means here what :data:`PROPOSED` says and no
more: the proposals of the tracks were made one at a time, and together they are no configuration. What a campaign runs
under is what its campaign.json names.

``python -m friday_one.methods`` prints the table.
"""

from __future__ import annotations

import dataclasses
import importlib
from collections.abc import Callable, Mapping
from typing import Any

TRACKS = ("actor", "proposer", "curator", "evidence", "library", "quality", "infra", "reporting", "transfer", "outcome", "inquiry", "motion")
"""One module of options per development track; an option's name begins with its module's name and a dot."""

CLASSES = ("method", "conditions", "evaluator")
SECTION = "methods"
PROPOSED = "proposed by its track for a future experiment; not an agreed configuration; no value has been run live"
"""What ``recommended`` of an option means, in the words every table prints over it."""


@dataclasses.dataclass(frozen=True)
class Option:
    """One option: its name ``<track>.<name>``, the default that reproduces 1.0, what it may be set to and what it changes.

    ``allowed`` is a tuple of the values it takes, or a function answering whether a value is one (then ``allowed_told``
    says which in words). ``objectives`` names the research objectives it bears on (1 execute with care, 2 learn when
    skills apply and what they achieve, 3 reuse what transfers). ``costs`` says what enabling it adds to a campaign's
    budget in words (episodes, tokens), or "" when nothing."""

    name: str
    default: Any
    changes: str
    summary: str
    allowed: tuple[Any, ...] | Callable[[Any], bool] = (False, True)
    allowed_told: str = ""
    objectives: tuple[int, ...] = ()
    costs: str = ""
    recommended: Any = None
    """The value the option's track proposes for a future experiment (:data:`PROPOSED`); None: nothing is proposed. Nothing reads it to run a campaign."""
    also_changes: tuple[str, ...] = ()
    """What the option changes beside ``changes`` when it is away from its default: other names of :data:`CLASSES`, never its own, by the rule at the head of
    this module. A contrast in which such an option alone differs is one of two classes, and :mod:`friday_one.planned_contrast` says so. The field is the
    option's and not a value's: a value that moves nothing of the other class is told of both as well, so it can say too much, never too little. The refusal of an option in an evaluation (:mod:`friday_one.config`) reads ``changes`` alone: it asks
    whether the option is an evaluator's, and what an option changes besides does not make it one."""
    zero_tokens: bool = False
    """Whether the option bears on the running of a frozen program, with no role: an evaluation of given programs
    (``evaluation`` of a campaign.json) may set such an option and no other."""
    zero_tokens_under: tuple[tuple[str, Any], ...] = ()
    """Pairs of an option and a value: the same holds of this option in a section that sets every one of them so, and in
    no other (what the Host reads when it composes a part at the start of a run is read with no role under
    ``evidence.handed_at: run``, and by a role's submission otherwise)."""

    def allows(self, value: Any) -> bool:
        if callable(self.allowed):
            try:
                return bool(self.allowed(value))
            except Exception:  # noqa: BLE001 - a validator that raises has not allowed the value
                return False
        return any(type(value) is type(one) and value == one for one in self.allowed)

    def told(self) -> str:
        return self.allowed_told or ", ".join(repr(one) for one in (self.allowed if not callable(self.allowed) else ()))


def declared() -> dict[str, Option]:
    """Every option by name, in the order of :data:`TRACKS` and then of each module's list. A module that declares an
    option under another track's prefix, twice, or with a default it does not itself allow, is a programming error."""
    found: dict[str, Option] = {}
    for track in TRACKS:
        module = importlib.import_module(f"{__name__}.{track}")
        for option in module.OPTIONS:
            if not option.name.startswith(track + ".") or len(option.name) <= len(track) + 1:
                raise ValueError(f"the option {option.name!r} of methods/{track}.py is named `{track}.<name>`")
            if option.name in found:
                raise ValueError(f"the option {option.name!r} is declared twice")
            if option.changes not in CLASSES:
                raise ValueError(f"the option {option.name!r} changes one of {CLASSES}")
            if not isinstance(option.also_changes, tuple) or len({option.changes, *option.also_changes}) != 1 + len(option.also_changes) or not set(option.also_changes) <= set(CLASSES):
                raise ValueError(f"what the option {option.name!r} also changes is a tuple of others of {CLASSES}, each once and not its own")
            if not option.allows(option.default):
                raise ValueError(f"the default of the option {option.name!r} is not a value it allows")
            if option.recommended is not None and not option.allows(option.recommended):
                raise ValueError(f"the value proposed for the option {option.name!r} is not a value it allows")
            found[option.name] = option
    return found


def problems(section: Any) -> list[str]:
    """What keeps ``section`` (the ``methods`` object of a campaign.json, or None) from naming options, all at once."""
    if section is None:
        return []
    if not isinstance(section, Mapping):
        return [f"`{SECTION}` is an object of option names and values"]
    options = declared()
    found: list[str] = []
    for name, value in section.items():
        option = options.get(name)
        if option is None:
            found.append(f"`{SECTION}.{name}` is no option of this version (python -m friday_one.methods lists them)")
        elif not option.allows(value):
            found.append(f"`{SECTION}.{name}` is one of: {option.told()}")
    return found


def needing_a_role(section: Any) -> list[str]:
    """The options ``section`` sets away from their default that say how a role works: an evaluation, which has none, would
    not be changed by them, and refuses them."""
    options = declared()
    section = section if isinstance(section, Mapping) else {}

    def no_role(option: Option) -> bool:
        return option.zero_tokens or (bool(option.zero_tokens_under) and all(
            name in section and type(section[name]) is type(wanted) and section[name] == wanted for name, wanted in option.zero_tokens_under))

    return [name for name, told in section.items()
            if name in options and not no_role(options[name]) and not (type(told) is type(options[name].default) and told == options[name].default)]


def _section(campaign: Any) -> Mapping[str, Any]:
    raw = getattr(campaign, "raw", campaign)
    section = raw.get(SECTION) if isinstance(raw, Mapping) else None
    return section if isinstance(section, Mapping) else {}


def value(campaign: Any, name: str) -> Any:
    """The value of option ``name`` in ``campaign`` (a :class:`friday_one.config.Campaign`, the raw campaign.json, or
    None for the defaults): what its ``methods`` section says, else the option's default. An undeclared name is a
    ``KeyError``: an option is declared before it is read."""
    option = declared()[name]
    section = _section(campaign) if campaign is not None else {}
    return section[name] if name in section else option.default


def effective(campaign: Any) -> dict[str, Any]:
    """Every declared option with the value ``campaign`` runs under (for a registration and for a report)."""
    section = _section(campaign) if campaign is not None else {}
    return {name: (section[name] if name in section else option.default) for name, option in declared().items()}


def departures(campaign: Any) -> dict[str, Any]:
    """The options ``campaign`` sets away from the 1.0 default: empty for a campaign that runs the 1.0 method."""
    options = declared()
    return {name: told for name, told in effective(campaign).items() if not (type(told) is type(options[name].default) and told == options[name].default)}


def recommended() -> dict[str, Any]:
    """Every option whose track proposes a value other than the default, with that value (:data:`PROPOSED`). It has the form of a ``methods`` section and is
    no proposal of one: some of these values do not go together, as their texts say, and :func:`problems` does not refuse that."""
    return {name: option.recommended for name, option in declared().items()
            if option.recommended is not None and not (type(option.recommended) is type(option.default) and option.recommended == option.default)}


def table() -> str:
    """The options as a Markdown table (the registration's and the documents' one source)."""
    lines = ["| option | class | default (1.0) | allowed | " + PROPOSED + " | objectives | adds to the budget | what it does |", "|---|---|---|---|---|---|---|---|"]
    for name, option in declared().items():
        lines.append(f"| `{name}` | {', '.join((option.changes, *option.also_changes))} | `{option.default!r}` | {option.told()} | "
                     f"{'' if option.recommended is None else f'`{option.recommended!r}`'} | {', '.join(str(one) for one in option.objectives)} | {option.costs} | {option.summary} |")
    return "\n".join(lines)
