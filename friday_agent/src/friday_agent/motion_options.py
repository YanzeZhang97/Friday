"""The options of the motion tools as a plan carries them: which there are, their values, and the one form they have.

What an option does is where it acts (:mod:`friday_agent.api`); here is only what a freeze and a run have to agree on. A
tool's signature and the digest of its text are part of the bundle hash, so what changes them is on the plan of the
episode: the freeze of a program computes its bundle from its plan alone, and its runs are refused under another.

A plan names the options that are away from their default and no other (:func:`canonical`), and nothing when there is none:
an option that comes later leaves every plan, record and bundle that does not name it as it was.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

# Each option by its name with its values; the first is the default and gives today's tools, texts and answers.
VALUES: dict[str, tuple[str, ...]] = {
    "answers": ("plain", "located"),
    "given_start": ("unoffered", "offered"),
    "path_second_look": ("off", "tell"),
    "held_undeclared": ("unsaid", "mark"),
}

Carried = tuple[tuple[str, str], ...]


def canonical(given: Any) -> Carried | None:
    """``given`` (a mapping, pairs, or None) as a plan carries it: the pairs that are away from their default, in the order
    of their names; None when there is none. ``ValueError`` names an option or a value this framework does not have."""
    if given is None:
        return None
    pairs = list(given.items()) if isinstance(given, Mapping) else [tuple(pair) for pair in given] if isinstance(given, Sequence) and not isinstance(given, str) else [()]
    if any(len(pair) != 2 for pair in pairs) or len({pair[0] for pair in pairs}) != len(pairs):
        raise ValueError("the options of the motion tools are names and values, each name once")
    for name, value in pairs:
        if name not in VALUES:
            raise ValueError(f"`motion.{name}` is no option of the motion tools of this framework")
        if type(value) is not str or value not in VALUES[name]:
            raise ValueError(f"`motion.{name}` is one of {', '.join(VALUES[name])}, not {value!r}")
    return tuple(sorted((name, value) for name, value in pairs if value != VALUES[name][0])) or None


def value(carried: Carried | None, name: str) -> str:
    """The value of option ``name`` under what a plan carries."""
    return dict(carried or ()).get(name, VALUES[name][0])


def differences(frozen: Any, named: Any) -> str | None:
    """How what a bundle was frozen under differs from what its run names, option by option; None when it does not."""
    one, two = (dict(given or ()) for given in (frozen, named))
    told = [f"`motion.{name}` {one.get(name, _DEFAULT)} and the run names {two.get(name, _DEFAULT)}" for name in sorted({*one, *two}) if one.get(name) != two.get(name)]
    return "; ".join(told) or None


_DEFAULT = "at its default"
