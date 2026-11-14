"""The shared usage ledger of one experimental cycle.

One allowance covers every offline model call of the cycle: the rehearsal,
offline analysis and revisions, every experimental role, their subcalls and
retries, and the final report. It is not divided into caps per session. The
ledger is a file of the host, appended to and never rewritten; its state is
what replaying the file gives.

Counting (the convention of plan v0.8.1)::

    budget_tokens     = input_tokens + cache_creation_input_tokens + output_tokens
    full_usage_tokens = budget_tokens + cache_read_input_tokens

Cache reads are not charged to the allowance; the complete usage that a
session returned is kept beside the counted number. A usage record that lacks
one of the four fields is not counted as if the field were zero: the session
is recorded as not counted and the ledger refuses further sessions until the
operator has settled it.

What the ledger can and cannot hold to: a session is refused *before it
starts* when the ledger is stopped or when its estimate does not fit what is
left. During a session the launcher adds up the usage the stream reports and
stops the session when the allowance is reached. Neither is a limit on a
single request: the request that crosses the allowance is paid for, the
ledger then records the overrun and starts nothing more. The usage of the
implementation model is not in this ledger (:func:`record_implementation_usage`).

The development clock. ``development_clock_start`` is the event of the first
rule (the earlier of the first offline model call of the development phase or
the first development reset) and is never rewritten. An *amendment* (the
operator's entry of a ruling of the user, :meth:`UsageLedger.amend_development_clock`)
separates what came before it from the development window: after it the
window of the campaign's hours starts at the first development session of an
actor, and only once the interfaces that session needs were declared ready
(:meth:`UsageLedger.declare_interfaces_ready`). The amendment adds entries and
changes none: the original start, every charge and every earlier entry stay.
Once the window has started it binds: no development session and no
development reset starts after its end.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from friday_agent.campaign import validate_campaign

SCHEMA = 1
USAGE_FIELDS = ("input_tokens", "cache_creation_input_tokens", "output_tokens", "cache_read_input_tokens")
_MODEL_USAGE_FIELDS = {
    "input_tokens": "inputTokens",
    "cache_creation_input_tokens": "cacheCreationInputTokens",
    "output_tokens": "outputTokens",
    "cache_read_input_tokens": "cacheReadInputTokens",
}
PHASES = ("rehearsal", "development", "confirmation", "report")
# How a session can end, as the launcher tells it.
STATUSES = (
    "ok",
    "error",
    "timeout",
    "stopped_at_allowance",
    "limit_reached",
    "auth_failed",
    "model_mismatch",
    "effort_mismatch",
    "extra_usage",
    "failed_to_start",
)
# After these the cycle is stopped until the operator says otherwise: progress is kept,
# and nothing switches to another billing route, to paid extra usage or to another model.
STOPPING_STATUSES = ("limit_reached", "auth_failed", "model_mismatch", "effort_mismatch", "extra_usage")


class LedgerRefusal(Exception):
    """A session may not start. ``reasons`` say why."""

    def __init__(self, reasons: tuple[str, ...]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons


class UsageIncomplete(ValueError):
    """A usage record lacks a field that is counted; a missing field is not a zero."""


def _count(value: Any, name: str) -> int:
    if type(value) is not int or value < 0:
        raise UsageIncomplete(f"{name} is not a token count")
    return value


def normal_usage(usage: Any) -> dict[str, int]:
    """The four counted fields of a usage record of the API form; refuse when one is missing."""
    if not isinstance(usage, Mapping):
        raise UsageIncomplete("no usage record")
    return {name: _count(usage.get(name), name) for name in USAGE_FIELDS}


def usage_of_models(model_usage: Any) -> dict[str, int]:
    """The four counted fields summed over the per-model usage of a session (all its calls and subcalls)."""
    if not isinstance(model_usage, Mapping) or not model_usage:
        raise UsageIncomplete("no per-model usage record")
    total = dict.fromkeys(USAGE_FIELDS, 0)
    for model, record in model_usage.items():
        if not isinstance(record, Mapping):
            raise UsageIncomplete(f"the usage of {model} is not a record")
        for name, key in _MODEL_USAGE_FIELDS.items():
            total[name] += _count(record.get(key), f"{model}.{key}")
    return total


def budget_tokens(usage: Mapping[str, int]) -> int:
    """What is charged to the allowance: everything but cache reads."""
    counted = normal_usage(usage)
    return counted["input_tokens"] + counted["cache_creation_input_tokens"] + counted["output_tokens"]


def full_usage_tokens(usage: Mapping[str, int]) -> int:
    return budget_tokens(usage) + normal_usage(usage)["cache_read_input_tokens"]


class UsageLedger:
    """The ledger file of one cycle. Every change is one appended line."""

    def __init__(
        self,
        path: Path,
        entries: list[dict[str, Any]],
        clock: Callable[[], float],
        rehearsals_of_campaign: int,
        window_s: float,
    ) -> None:
        self.path = path
        self._entries = entries
        self._clock = clock
        self._rehearsals_of_campaign = rehearsals_of_campaign
        self._window_s = window_s

    # ----------------------------------------------------------------- opening
    @classmethod
    def open(
        cls, path: Path | str, *, campaign: Mapping[str, Any], clock: Callable[[], float] = time.time
    ) -> UsageLedger:
        """Open the ledger of ``campaign`` at ``path``, creating it with the campaign's allowance.

        An existing ledger has to be the ledger of this campaign with this
        allowance and this counting: one cycle, one ledger, one allowance. The
        number of rehearsals is not part of that identity: it is what the
        ledger was opened with and what the operator entered since
        (:meth:`approve_rehearsals`), and a rehearsal starts only while it is
        the number of the campaign.
        """
        validate_campaign(campaign)
        path = Path(path)
        approved = campaign["rehearsal"]["approved_count"]
        window_s = campaign["development_clock"]["hours"] * 3600.0
        head = {
            "entry": "open",
            "schema": SCHEMA,
            "campaign": campaign["campaign"],
            "allowance_tokens": campaign["budget"]["shared_tokens"],
            "counting": campaign["budget"]["counting"],
        }
        if path.exists():
            with open(path, encoding="utf-8") as stream:
                entries = [json.loads(line) for line in stream if line.strip()]
            if not entries or {key: entries[0].get(key) for key in head} != head:
                raise ValueError(f"{path} is not the ledger of this campaign and its allowance")
            if type(entries[0].get("rehearsals_approved")) is not int:
                raise ValueError(f"{path} does not say how many rehearsals it was opened with")
            return cls(path, entries, clock, approved, window_s)
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        ledger = cls(path, [], clock, approved, window_s)
        ledger._append({**head, "rehearsals_approved": approved}, create=True)
        return ledger

    def _append(self, entry: dict[str, Any], *, create: bool = False) -> dict[str, Any]:
        entry = {**entry, "time": self._clock()}
        line = json.dumps(entry, sort_keys=True, allow_nan=False) + "\n"
        flags = os.O_WRONLY | os.O_APPEND | (os.O_CREAT | os.O_EXCL if create else 0)
        descriptor = os.open(self.path, flags, 0o600)
        try:
            os.write(descriptor, line.encode("utf-8"))
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        self._entries.append(entry)
        return entry

    # ------------------------------------------------------------------- state
    @property
    def entries(self) -> tuple[dict[str, Any], ...]:
        return tuple(self._entries)

    @property
    def allowance_tokens(self) -> int:
        return self._entries[0]["allowance_tokens"]

    def _ends(self) -> list[dict[str, Any]]:
        return [entry for entry in self._entries if entry["entry"] == "session_end"]

    @property
    def spent_tokens(self) -> int:
        """Tokens charged to the allowance by the sessions that ended and could be counted."""
        return sum(entry["budget_tokens"] for entry in self._ends() if entry["budget_tokens"] is not None)

    @property
    def remaining_tokens(self) -> int:
        return self.allowance_tokens - self.spent_tokens

    @property
    def open_sessions(self) -> tuple[str, ...]:
        ended = {entry["session"] for entry in self._ends()}
        return tuple(
            entry["session"]
            for entry in self._entries
            if entry["entry"] == "session_start" and entry["session"] not in ended
        )

    @property
    def blocked(self) -> tuple[str, ...]:
        """Why no further session may start; empty when one may."""
        reasons: list[str] = []
        if self.spent_tokens > self.allowance_tokens:
            reasons.append("allowance_overrun")
        elif self.spent_tokens == self.allowance_tokens:
            reasons.append("allowance_used_up")
        reasons.extend(f"session_not_ended:{session}" for session in self.open_sessions)
        settled = {entry["session"] for entry in self._entries if entry["entry"] == "settled"}
        reasons.extend(
            f"usage_not_counted:{entry['session']}"
            for entry in self._ends()
            if entry["budget_tokens"] is None and entry["session"] not in settled
        )
        stop: str | None = None
        for entry in self._entries:
            if entry["entry"] == "session_end" and entry["status"] in STOPPING_STATUSES:
                stop = f"stopped:{entry['status']}:{entry['session']}"
            elif entry["entry"] == "resumed":
                stop = None
        if stop is not None:
            reasons.append(stop)
        return tuple(reasons)

    def rehearsals_started(self) -> int:
        return sum(1 for entry in self._entries if entry["entry"] == "rehearsal_start")

    @property
    def rehearsals_approved(self) -> int:
        """How many rehearsals this ledger holds as approved: the operator's last entry, else what it was opened with."""
        approved = self._entries[0]["rehearsals_approved"]
        for entry in self._entries:
            if entry["entry"] == "rehearsals_approved":
                approved = entry["count"]
        return approved

    def rehearsal_refusal(self) -> tuple[str, ...]:
        """Why no rehearsal may start now; empty when one may."""
        if self.rehearsals_approved != self._rehearsals_of_campaign:
            # The configuration and the ledger have to say the same before anything is charged.
            return ("rehearsal_approval_differs_from_the_campaign",)
        if self.rehearsals_started() >= self.rehearsals_approved:
            return ("rehearsal_already_used",)
        return ()

    def _first(self, kind: str) -> dict[str, Any] | None:
        return next((entry for entry in self._entries if entry["entry"] == kind), None)

    @property
    def development_clock_started_at(self) -> float | None:
        """When the development clock was first started, or None. A rehearsal does not start it.

        This is the original event and stays what it was after an amendment;
        what binds is :attr:`development_window_started_at`.
        """
        entry = self._first("development_clock_start")
        return None if entry is None else entry["time"]

    @property
    def development_clock_amended(self) -> bool:
        return self._first("development_clock_amendment") is not None

    @property
    def development_interfaces_ready(self) -> bool:
        return self._first("development_interfaces_ready") is not None

    @property
    def development_window_started_at(self) -> float | None:
        """When the development window of the campaign's hours started, or None.

        Without an amendment it is the original clock start. After an
        amendment it is the first development session of an actor that
        started once the interfaces were declared ready.
        """
        if not self.development_clock_amended:
            return self.development_clock_started_at
        entry = self._first("development_window_start")
        return None if entry is None else entry["time"]

    @property
    def development_window_ends_at(self) -> float | None:
        started = self.development_window_started_at
        return None if started is None else started + self._window_s

    def _development_refusal(self, role: str | None, now: float) -> tuple[str, ...]:
        """Why nothing of the development phase may start now; ``role`` is None for a reset."""
        if self.development_clock_amended and self.development_window_started_at is None:
            if role is None:
                return ("development_window_not_started",)
            if not self.development_interfaces_ready:
                return ("development_interfaces_not_declared_ready",)
            if role != "actor":
                return ("development_window_opens_with_an_actor_session",)
        ends = self.development_window_ends_at
        if ends is not None and now >= ends:
            return ("development_window_over",)
        return ()

    def summary(self) -> dict[str, Any]:
        ends = self._ends()
        return {
            "campaign": self._entries[0]["campaign"],
            "allowance_tokens": self.allowance_tokens,
            "spent_tokens": self.spent_tokens,
            "remaining_tokens": self.remaining_tokens,
            "full_usage_tokens": sum(entry["full_usage_tokens"] or 0 for entry in ends),
            "sessions": len(ends),
            "sessions_not_reconciled": [entry["session"] for entry in ends if not entry["reconciled"]],
            "blocked": list(self.blocked),
            "rehearsals_started": self.rehearsals_started(),
            "rehearsals_approved": self.rehearsals_approved,
            "development_clock_started_at": self.development_clock_started_at,
            "development_clock_amended": self.development_clock_amended,
            "development_interfaces_ready": self.development_interfaces_ready,
            "development_window_started_at": self.development_window_started_at,
            "development_window_ends_at": self.development_window_ends_at,
        }

    # ---------------------------------------------------------------- sessions
    def start_rehearsal(self, note: str) -> None:
        """Record the start of a rehearsal; refuse one more than was approved."""
        refusal = self.rehearsal_refusal()
        if refusal:
            raise LedgerRefusal(refusal)
        self._append({"entry": "rehearsal_start", "note": note})

    def approve_rehearsals(self, count: int, *, by: str, note: str) -> None:
        """The operator's entry that ``count`` rehearsals are approved in all, with who said so and where.

        The number is only ever raised, and only to the number of the campaign
        configuration: a further rehearsal needs the configuration of record
        and this entry, never one of them alone.
        """
        if type(count) is not int or count <= self.rehearsals_approved:
            raise ValueError("an approval raises the number of rehearsals")
        if count != self._rehearsals_of_campaign:
            raise ValueError("the campaign configuration does not approve this number of rehearsals")
        if not all(type(text) is str and text.strip() for text in (by, note)):
            raise ValueError("an approval says who gave it and where it is recorded")
        self._append({"entry": "rehearsals_approved", "count": count, "by": by, "note": note})

    def start_development_clock(self, reason: str) -> float:
        """Start the development clock once: at the first offline model call of the formal
        development phase or at the first development reset, whichever the caller meets first."""
        started = self.development_clock_started_at
        if started is None:
            started = self._append({"entry": "development_clock_start", "reason": reason})["time"]
        return started

    def amend_development_clock(self, *, by: str, note: str) -> dict[str, Any]:
        """The operator's entry of a ruling that separates what came before from the development window.

        Nothing is rewritten: the original clock start, every charge and every
        earlier entry stay as they are. From this entry on the window of the
        campaign's hours starts at the first development session of an actor
        after the interfaces were declared ready.
        """
        if self.development_clock_amended:
            raise ValueError("the development clock is already amended")
        if not all(type(text) is str and text.strip() for text in (by, note)):
            raise ValueError("an amendment says who gave it and where it is recorded")
        return self._append(
            {
                "entry": "development_clock_amendment",
                "by": by,
                "note": note,
                "original_start": self.development_clock_started_at,
                "window_starts_at": "first_development_actor_session_after_interfaces_ready",
                "kept": ["original_clock_start", "token_charges", "episode_history"],
            }
        )

    def declare_interfaces_ready(
        self, *, by: str, note: str, interfaces: tuple[str, ...], framework_version: str
    ) -> dict[str, Any]:
        """The operator's entry that the interfaces the first development actor session needs are there."""
        if not self.development_clock_amended:
            raise ValueError("only an amended clock waits for interfaces: amend the development clock first")
        if self.development_interfaces_ready:
            raise ValueError("the interfaces were already declared ready")
        if not interfaces or not all(type(name) is str and name.strip() for name in interfaces):
            raise ValueError("a readiness entry names the interfaces that are ready")
        if not all(type(text) is str and text.strip() for text in (by, note, framework_version)):
            raise ValueError("a readiness entry says who gave it, where it is recorded and for which framework version")
        return self._append(
            {
                "entry": "development_interfaces_ready",
                "by": by,
                "note": note,
                "interfaces": list(interfaces),
                "framework_version": framework_version,
            }
        )

    def development_reset_refusal(self) -> tuple[str, ...]:
        """Why no reset of the development phase may start now; empty when one may. Nothing is entered."""
        if not self.development_clock_amended and self.development_clock_started_at is None:
            return ()  # the first reset starts the clock
        return self._development_refusal(None, self._clock())

    def start_development_reset(self, reason: str) -> float:
        """Record a reset of the development phase and return when the window started; refuse outside it.

        Without an amendment the first such reset starts the clock, as before.
        After an amendment a reset does not open the window: an actor session does.
        """
        now = self._clock()
        if not self.development_clock_amended:
            self.start_development_clock(reason)
        refusal = self._development_refusal(None, now)
        if refusal:
            raise LedgerRefusal(refusal)
        self._append({"entry": "development_reset", "reason": reason})
        started = self.development_window_started_at
        assert started is not None
        return started

    def start_session(
        self,
        *,
        role: str,
        phase: str,
        model: str,
        effort: str,
        estimate_tokens: int,
        claude_code_version: str | None,
    ) -> str:
        """Record that a session is about to start and return its ledger id; refuse when it may not."""
        if phase not in PHASES:
            raise ValueError(f"phase must be one of {PHASES}")
        if type(estimate_tokens) is not int or estimate_tokens <= 0:
            raise ValueError("estimate_tokens must be a positive integer: a session is estimated before it starts")
        reasons = list(self.blocked)
        if not reasons and estimate_tokens > self.remaining_tokens:
            reasons.append("estimate_beyond_what_is_left")
        if not reasons and phase == "development":
            reasons.extend(self._development_refusal(role, self._clock()))
        if reasons:
            raise LedgerRefusal(tuple(reasons))
        if phase == "development":
            if not self.development_clock_amended:
                self.start_development_clock("first offline model call of the development phase")
            elif self.development_window_started_at is None:
                self._append(
                    {
                        "entry": "development_window_start",
                        "reason": "first development actor session after the amendment",
                        "role": role,
                    }
                )
        session = uuid.uuid4().hex
        self._append(
            {
                "entry": "session_start",
                "session": session,
                "role": role,
                "phase": phase,
                "model_requested": model,
                "effort_requested": effort,
                "estimate_tokens": estimate_tokens,
                "claude_code_version": claude_code_version,
            }
        )
        return session

    def end_session(
        self,
        session: str,
        *,
        status: str,
        usage: Mapping[str, Any] | None,
        reconciled: bool,
        raw: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Record how a session ended and what it used.

        ``usage`` is the usage to count, in the four API fields; ``None``, or
        a record that lacks a field, is recorded as not counted. ``reconciled``
        says whether it is the usage the session returned at its end (True) or
        only what was added up from its stream (False). ``raw`` is everything
        the session reported about itself, kept as it came.
        """
        if session not in self.open_sessions:
            raise ValueError("not a session of this ledger that is still open")
        if status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        try:
            counted: dict[str, int] | None = normal_usage(usage)
            charged: int | None = budget_tokens(counted)
            full: int | None = full_usage_tokens(counted)
        except UsageIncomplete:
            counted, charged, full = None, None, None
        before = self.spent_tokens
        return self._append(
            {
                "entry": "session_end",
                "session": session,
                "status": status,
                "usage": counted,
                "budget_tokens": charged,
                "full_usage_tokens": full,
                "reconciled": bool(reconciled) and charged is not None,
                "overrun_tokens": max(0, before + (charged or 0) - self.allowance_tokens),
                "raw": dict(raw),
            }
        )

    # ---------------------------------------------------- the operator's entries
    def settle(self, session: str, *, by: str, note: str, usage: Mapping[str, Any]) -> dict[str, Any]:
        """The operator's count for a session whose usage could not be counted."""
        if not any(entry["session"] == session and entry["budget_tokens"] is None for entry in self._ends()):
            raise ValueError("not a session whose usage is uncounted")
        counted = normal_usage(usage)
        self._append({"entry": "settled", "session": session, "by": by, "note": note})
        return self._append(
            {
                "entry": "session_end",
                "session": f"{session}:settled",
                "status": "ok",
                "usage": counted,
                "budget_tokens": budget_tokens(counted),
                "full_usage_tokens": full_usage_tokens(counted),
                "reconciled": False,
                "overrun_tokens": max(0, self.spent_tokens + budget_tokens(counted) - self.allowance_tokens),
                "raw": {"settled_by": by, "note": note},
            }
        )

    def resume(self, *, by: str, note: str) -> None:
        """The operator's word that a stopped cycle goes on (after a limit reset or a new login)."""
        if not any(reason.startswith("stopped:") for reason in self.blocked):
            raise ValueError("the ledger is not stopped")
        self._append({"entry": "resumed", "by": by, "note": note})


def record_implementation_usage(path: Path | str, *, model: str, effort: str, source: str, usage: Any) -> None:
    """Append one line to the separate record of the implementation model's usage.

    This is not the experimental ledger and nothing here is charged to the
    allowance. A session cannot read its own usage: the lines are what the
    operator copies from the client's usage display, with where it came from.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    entry = {"entry": "implementation_usage", "model": model, "effort": effort, "source": source, "usage": usage}
    line = json.dumps({**entry, "time": time.time()}, sort_keys=True) + "\n"
    descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        os.write(descriptor, line.encode("utf-8"))
    finally:
        os.close(descriptor)
