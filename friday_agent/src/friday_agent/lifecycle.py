"""Episode lifecycle gate.

Every native control step of an episode -- settle, action, hold or recovery --
is authorised and charged here before it is sent. Two different things can
stop steps:

* ``cancel_action`` ends the action in flight. Its remaining commands are
  refused, and a new action (hold, observe, recover, a new plan) passes the
  gate again within the budget.
* ``terminate_episode`` latches the whole episode. Nothing is sent afterwards,
  whoever asks and however often.

The gate only uses public quantities: step counts, an injected clock and
requests made by public monitors. It never reads the simulator's reward, its
success predicate or the ``done`` flag derived from it.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum


class TerminationReason(str, Enum):
    """Why an episode stopped accepting control steps."""

    STEP_BUDGET = "step_budget"
    WALL_CLOCK = "wall_clock"
    EXTERNAL = "external"
    NATIVE_FAULT = "native_fault"
    HOST_FAULT = "host_fault"
    RECOVERY_BUDGET = "recovery_budget"
    DECLARED_DONE = "declared_done"
    STOP_UNKNOWN = "stop_unknown"
    PROGRAM_END = "program_end"


DECLARATIONS = ("done", "unknown")


@dataclass(frozen=True)
class LifecycleLimits:
    """Limits of one episode. ``wall_clock_s=None`` means not enforced in-process."""

    step_budget: int
    native_horizon: int
    settle_steps: int
    wall_clock_s: float | None
    max_recoveries: int

    def __post_init__(self) -> None:
        for name in ("step_budget", "native_horizon", "settle_steps", "max_recoveries"):
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f"{name} must be a non-negative integer")
        if self.step_budget <= self.settle_steps:
            raise ValueError("step_budget must be larger than settle_steps: settle steps are charged")
        if self.native_horizon < self.step_budget:
            # The native environment counts the same steps (settle included). With its
            # horizon at or above the budget, Friday's own count always ends the episode
            # first, and the native end-of-episode behaviour is never reached.
            raise ValueError(
                "native_horizon must cover step_budget, so that Friday's own count ends the episode"
            )
        if self.wall_clock_s is not None and not self.wall_clock_s > 0:
            raise ValueError("wall_clock_s must be positive or None")


@dataclass(frozen=True)
class Refusal:
    """Why a step may not be sent: the action was cancelled, or the episode ended."""

    kind: str  # "cancelled" | "terminated"
    reason: str


class StepRefused(Exception):
    """Raised by the gate instead of sending a native step."""

    def __init__(self, refusal: Refusal) -> None:
        super().__init__(f"{refusal.kind}: {refusal.reason}")
        self.refusal = refusal


@dataclass
class ActionScope:
    """One public action in flight (one tool call, one hold, one recovery)."""

    scope_id: int
    name: str
    cancelled: bool = False
    cancel_reason: str | None = None


class EpisodeLifecycle:
    """Single-use gate and counter for one episode."""

    def __init__(self, limits: LifecycleLimits, *, clock: Callable[[], float] = time.monotonic) -> None:
        self.limits = limits
        self._clock = clock
        self._started_at: float | None = None
        self._charged = 0
        self._sent = 0
        self._recoveries = 0
        self._scopes: list[ActionScope] = []
        self._next_scope_id = 0
        self._termination: TerminationReason | None = None
        self._declaration: str | None = None
        self.events: list[dict[str, object]] = []

    # ------------------------------------------------------------------ state
    @property
    def charged_steps(self) -> int:
        return self._charged

    @property
    def sent_steps(self) -> int:
        return self._sent

    @property
    def steps_remaining(self) -> int:
        return max(0, self.limits.step_budget - self._charged)

    @property
    def recoveries_used(self) -> int:
        return self._recoveries

    @property
    def terminated(self) -> bool:
        return self._termination is not None

    @property
    def termination_reason(self) -> TerminationReason | None:
        return self._termination

    @property
    def declaration(self) -> str | None:
        return self._declaration

    def public_state(self) -> dict[str, object]:
        return {
            "step_budget": self.limits.step_budget,
            "steps_charged": self._charged,
            "steps_remaining": self.steps_remaining,
            "recoveries_used": self._recoveries,
            "max_recoveries": self.limits.max_recoveries,
            "terminated": self.terminated,
            "termination_reason": None if self._termination is None else self._termination.value,
            "declaration": self._declaration,
        }

    # ------------------------------------------------------------------- gate
    def start_episode(self) -> None:
        if self._started_at is not None:
            raise RuntimeError("an EpisodeLifecycle is single-use: one object per episode")
        self._started_at = self._clock()

    def refusal(self) -> Refusal | None:
        """Tell whether the next step would be refused, without charging it."""
        if self._started_at is None:
            raise RuntimeError("episode not started")
        if self._termination is None:
            limit = self.limits.wall_clock_s
            if limit is not None and self._clock() - self._started_at >= limit:
                self.terminate_episode(TerminationReason.WALL_CLOCK)
            elif self._charged >= self.limits.step_budget:
                self.terminate_episode(TerminationReason.STEP_BUDGET)
        if self._termination is not None:
            return Refusal("terminated", self._termination.value)
        if self._scopes and self._scopes[-1].cancelled:
            return Refusal("cancelled", self._scopes[-1].cancel_reason or "cancelled")
        return None

    def authorise_step(self) -> None:
        """Charge one step, or raise :class:`StepRefused`."""
        refusal = self.refusal()
        if refusal is not None:
            raise StepRefused(refusal)
        self._charged += 1

    def step_sent(self) -> None:
        """The native environment returned from the step that was just charged."""
        self._sent += 1

    def native_fault(self, exception_type: str) -> None:
        """The native environment raised inside a charged step: its state is undefined."""
        self._event("native_fault", exception_type=exception_type)
        self.terminate_episode(TerminationReason.NATIVE_FAULT)

    def host_fault(self, kind: str, exception_type: str) -> None:
        """A record of the episode could not be written: the episode cannot be accounted for.

        Only the kind of the record and the type of the exception are kept here. The text of
        the exception can name host paths and what the host stores, and stays with the host.
        """
        self._event("host_fault", fault=kind, exception_type=exception_type)
        self.terminate_episode(TerminationReason.HOST_FAULT)

    # ----------------------------------------------------------------- scopes
    @contextmanager
    def action(self, name: str) -> Iterator[ActionScope]:
        scope = ActionScope(scope_id=self._next_scope_id, name=name)
        self._next_scope_id += 1
        self._scopes.append(scope)
        try:
            yield scope
        finally:
            self._scopes.remove(scope)

    def current_action(self) -> ActionScope | None:
        return self._scopes[-1] if self._scopes else None

    def cancel_action(self, reason: str) -> bool:
        """Cancel every action in flight; return False when there was none."""
        open_scopes = [scope for scope in self._scopes if not scope.cancelled]
        for scope in open_scopes:
            scope.cancelled = True
            scope.cancel_reason = reason
        self._event("cancel_action", reason=reason, actions=[scope.name for scope in open_scopes])
        return bool(open_scopes)

    def request_recovery(self, entry: str) -> bool:
        """Spend one recovery; when none is left the episode ends as unknown."""
        if self._recoveries >= self.limits.max_recoveries:
            self._event("recovery_refused", entry=entry)
            self.terminate_episode(TerminationReason.RECOVERY_BUDGET)
            return False
        self._recoveries += 1
        self._event("recovery_granted", entry=entry)
        return True

    # ------------------------------------------------------------ termination
    def terminate_episode(self, reason: TerminationReason, *, declaration: str = "unknown") -> bool:
        """Latch the end of the episode. The first reason wins; return False if already latched."""
        reason = TerminationReason(reason)
        if declaration not in DECLARATIONS:
            raise ValueError(f"declaration must be one of {DECLARATIONS}")
        if declaration == "done" and reason is not TerminationReason.DECLARED_DONE:
            raise ValueError("declaration 'done' is only recorded by a confirmed declare_done")
        if self._termination is not None:
            return False
        self._termination = reason
        self._declaration = declaration
        self._event("terminate_episode", reason=reason.value, declaration=declaration)
        return True

    def seal(self) -> dict[str, object]:
        """Close the episode after the program returned and give the final record."""
        self.terminate_episode(TerminationReason.PROGRAM_END)
        assert self._termination is not None
        return {
            "termination_reason": self._termination.value,
            "declaration": self._declaration,
            "charged_steps": self._charged,
            "sent_steps": self._sent,
            "recoveries_used": self._recoveries,
        }

    def _event(self, event: str, **fields: object) -> None:
        self.events.append({"event": event, "step": self._charged, **fields})
