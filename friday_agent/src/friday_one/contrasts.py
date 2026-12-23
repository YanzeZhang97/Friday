"""Whether a campaign got cheaper because it learned: contrasts in which the difficulty of the tasks cancels or is measured.

A falling cost over a campaign's tasks is not learning: later tasks may be easier, the framework faster, the model another.
Write the cost of task ``i`` in campaign ``c`` at position ``p`` (tasks closed before it)::

    log cost = campaign_c + difficulty_i + slope * p + framework + noise

One campaign alone cannot tell ``slope`` from the order of the difficulties. Two ways can:

- :func:`order_swap`: two campaigns met the same tasks at different positions. In the difference of the logs the difficulty cancels:
  ``d_i = (campaign_a - campaign_b) + slope * (p_ai - p_bi) + noise``. The slope is what a task costs less for each task closed
  before it, whatever its difficulty. It still holds the framework's changes over the campaign: ``extra`` takes such differences
  (a version's indicator, the calendar) where the records have them, and the result says which it has.
- :func:`with_covariate`: one campaign, with a cost of the same tasks measured by something that had no part of this library
  (another method started cold on each task) as the measure of difficulty.

Neither shows that the *library* did it: the position also stands for the operator's experience and the framework's changes. That
needs a run with the library taken away (:func:`tasks_needed` says how large). :func:`affectable` parts a task's cost into
what a library can lower and what the protocol fixes, which bounds any effect from above.

The task is the unit. Intervals are the least-squares t intervals of the log costs (a bootstrap over so few tasks is too narrow: at
14 to 24 tasks its 95 % interval held the truth in 89 to 93 of 100 simulated campaigns); the p-value permutes.
"""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from scipy import stats

DRAWS = 4000


@dataclasses.dataclass(frozen=True)
class Slope:
    """``per_task``: change of the cost for each task closed before, as a factor less one (-0.02: 2 % cheaper each)."""

    n: int
    per_task: float
    interval_95: tuple[float, float]
    p_permutation: float
    residual_sd_log: float
    level: float  # the intercept, as a factor
    level_interval_95: tuple[float, float]
    adjusted_for: tuple[str, ...] = ()

    def told(self) -> dict[str, Any]:
        out = dataclasses.asdict(self)
        return {key: ([round(x, 4) for x in value] if isinstance(value, tuple) and value and isinstance(value[0], float) else round(value, 4) if isinstance(value, float) else value) for key, value in out.items()}


def _fit(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, float]:
    answer, *_rest = np.linalg.lstsq(x, y, rcond=None)
    left = y - x @ answer
    return answer, float(np.sqrt((left @ left) / max(1, len(y) - x.shape[1])))


def _slope(position: Sequence[float], y: Sequence[float], extra: Mapping[str, Sequence[float]] | None, seed: int) -> Slope:
    extra = {name: values for name, values in (extra or {}).items() if len(set(values)) > 1}
    where, told = np.asarray(position, float), np.asarray(y, float)
    others = np.column_stack([np.ones(len(told)), *(np.asarray(values, float) for values in extra.values())])
    if len(told) < others.shape[1] + 3:
        raise ValueError(f"{len(told)} tasks are too few for a slope with {others.shape[1]} other terms")
    design = np.column_stack([where, others])
    if np.linalg.matrix_rank(design) < design.shape[1]:
        raise ValueError("the position cannot be told from the other terms in these records")
    answer, spread = _fit(design, told)
    draw = np.random.default_rng(seed)
    error = spread * np.sqrt(np.diag(np.linalg.inv(design.T @ design)))
    reach = float(stats.t.ppf(0.975, len(told) - design.shape[1]))
    # permutation (Freedman and Lane): the residuals without the position are dealt to the tasks anew
    base, _spread = _fit(others, told)
    left = told - others @ base
    beyond = sum(abs(_fit(design, others @ base + draw.permutation(left))[0][0]) >= abs(answer[0]) - 1e-12 for _ in range(DRAWS))
    low, high = answer[0] - reach * error[0], answer[0] + reach * error[0]
    low_level, high_level = answer[1] - reach * error[1], answer[1] + reach * error[1]
    return Slope(len(told), math.expm1(answer[0]), (math.expm1(low), math.expm1(high)), (beyond + 1) / (DRAWS + 1), spread, math.exp(answer[1]), (math.exp(low_level), math.exp(high_level)), tuple(extra))


def order_swap(a: Mapping[str, Mapping[str, Any]], b: Mapping[str, Mapping[str, Any]], *, cost: str, position: str = "position", extra: Sequence[str] = (), seed: int = 0) -> dict[str, Any]:
    """The slope over the tasks both campaigns closed. ``a``, ``b``: task -> its row (``position``, the cost, the ``extra`` terms)."""
    shared = [task for task in a if task in b and (a[task].get(cost) or 0) > 0 and (b[task].get(cost) or 0) > 0]
    moved = [float(a[task][position]) - float(b[task][position]) for task in shared]
    ratio = [math.log(a[task][cost] / b[task][cost]) for task in shared]
    told = _slope(moved, ratio, {name: [float(a[task][name]) - float(b[task][name]) for task in shared] for name in extra}, seed)
    return {"contrast": "order_swap", "cost": cost, "tasks": shared, "positions_moved": moved, "median_ratio": math.exp(float(np.median(ratio))), **told.told()}


def with_covariate(rows: Mapping[str, Mapping[str, Any]], difficulty: Mapping[str, float], *, cost: str, position: str = "position", extra: Sequence[str] = (), seed: int = 0) -> dict[str, Any]:
    """The slope within one campaign with ``log difficulty`` in the fit; ``explained``: the share of the variance of the log cost the
    difficulty explains alone (near zero: the covariate measures nothing, and the slope is that of one campaign alone)."""
    shared = [task for task in rows if (rows[task].get(cost) or 0) > 0 and (difficulty.get(task) or 0) > 0]
    y = [math.log(rows[task][cost]) for task in shared]
    hard = [math.log(difficulty[task]) for task in shared]
    told = _slope([float(rows[task][position]) for task in shared], y, {"log_difficulty": hard, **{name: [float(rows[task][name]) for task in shared] for name in extra}}, seed)
    together = float(np.corrcoef(hard, y)[0, 1]) if len(set(hard)) > 1 else 0.0
    return {"contrast": "with_covariate", "cost": cost, "tasks": shared, "explained_by_difficulty_alone": round(together ** 2, 4), **told.told()}


def tasks_needed(sd_log: float, factor: float, *, power: float = 0.8, paired: bool = True) -> int:
    """The tasks a future contrast needs to see a cost lowered to ``factor`` (0.8: a fifth less) at 5 % two-sided. ``sd_log``: the spread of
    the log ratio of one task run twice (paired: both arms run the same tasks) or of the log cost over tasks (not paired)."""
    if not 0 < factor < 1:
        raise ValueError("a factor under one is the effect sought")
    z = 1.959964 + {0.8: 0.841621, 0.9: 1.281552}[power]
    return math.ceil((1 if paired else 2) * (z * sd_log / math.log(factor)) ** 2) + 2


# ------------------------------------------------------------------------------------------------ what a library can lower
PARTS = {
    "to_the_first_accepted_program": "the Actor's work and practice until its program is accepted: what a library can lower",
    "finding_and_repairing_failures": "the Proposer's questions, its trials, the Actor's corrections and their retests: lowered only through a sturdier program",
    "registered_checks": "the accepted program from the ordinary start: fixed by the protocol",
    "building_the_library": "the Curator's work and its experiments, relinking: the library's own price",
}
STAGE_PART = (("develop", "to_the_first_accepted_program"), ("ordinary", "registered_checks"), ("late", "registered_checks"), ("challenge", "finding_and_repairing_failures"), ("curate", "building_the_library"), ("relink", "building_the_library"))


def part_of(stage: str) -> str | None:
    return next((part for start, part in STAGE_PART if stage.startswith(start)), None)


def affectable(by_stage: Mapping[str, float]) -> dict[str, Any]:
    """A cost by stage (seconds without the waits, tokens, episodes) by what a library can do about it. ``ceiling``: the share that would go if a
    library made the first program free; no effect of a library on the whole can be larger, the library's own price left out."""
    told: dict[str, float] = dict.fromkeys(PARTS, 0.0)
    unplaced = {}
    for stage, value in by_stage.items():
        part = part_of(stage)
        if part is None:
            unplaced[stage] = value
        else:
            told[part] += value
    whole = sum(told.values()) + sum(unplaced.values())
    return {"parts": told, "unplaced": unplaced, "total": whole, "ceiling": told["to_the_first_accepted_program"] / whole if whole else None}
