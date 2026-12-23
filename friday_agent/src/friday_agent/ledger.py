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

The amendments of 2026-11-14 (the user's instruction of that day, item 4) are
entries too, and change none:

* ``allowance_amendment`` raises the cumulative allowance of the cycle. The
  first line of the ledger keeps the number it was opened with; every charge
  stays; what is left is the new allowance minus everything charged so far.
  The configuration and the ledger have to say the same number before
  anything more is charged. A second amendment (the instruction of
  2026-11-14, about 17:30 CST: 3,000,000 to 4,500,000) is one more entry: the
  ledger takes the steps the configuration lists, one by one and in order.
* ``diagnostic_registered`` and ``diagnostic_trigger`` (framework 0.32.0, the user's decision of 2026-11-26,
  PROJECT.md D73): the campaign plans formal work against a number below the authorization, and what lies between
  them is a reserve for preregistered conditional diagnostics only. A diagnostic is registered with its trigger,
  its question and its allowance; the trigger that fired is recorded before the first draw; a session started under
  a diagnostic says so in its ``session_start`` and is charged to the reserve, and every other session is formal
  work, held to the plan. Nothing earlier is rewritten: every charge made before the plan counts as formal.
* ``development_round_not_run`` (framework 0.32.0) is the operator's entry that a round the campaign names is not
  run: a round whose own terms say when it is skipped leaves no window, no checkpoint and no episode, and the round
  after it is then the next one. The round in force stays what it was.
* ``development_round`` authorizes one further development round on the terms
  the campaign configuration names (hours, number of development episodes).
  ``development_round_ready`` is the operator's readiness checkpoint;
  ``development_round_start`` is written at the earlier of the first actor
  session or the first development reset of the round after that checkpoint,
  with the absolute start and end of the round's window. Preparation before
  the start is not in the window; once it has started, waiting is. A round
  whose terms say ``starts_at: earlier_of_first_session_or_development_reset_after_readiness_checkpoint``
  (framework 0.38.0) is opened by the first session of any role: a round
  that is the Curator's loop alone has no Actor session and no reset before
  the Curator's. While a
  round is authorized its window and its number of resets are what binds
  development; the earlier clock, its window and its resets stay on record.
* ``stage_start`` opens the window of a stage after development (the frozen
  checks, the final report), counted from entering the stage.

A campaign of its own (framework 0.48.0, the user's instruction of 2026-12-10,
PROJECT.md D125: "Give the experiment its own configuration and ledger. ...
Make the campaign-wide token ceiling, episode ceiling and time window
independently optional. ... Continue to record actual tokens, episodes and
elapsed time by task and for the campaign as a whole."). The ledger of a
configuration of ``schema_version: 2`` (:func:`friday_agent.campaign.own_campaign`)
is opened under that campaign's own name, and its first line holds its three
limits, each a number or ``None``. It has no round, no account, no rehearsal
and no amendment, and none of the entries above that belong to them:

* ``campaign_authorized`` is the operator's entry of the user's authorization,
  made once. Before it no session and no episode starts.
* ``campaign_start`` is written at the earlier of the first session or the
  first episode after the authorization, with the absolute start and, when the
  campaign names a window, its end. Preparation before the start is not in the
  window; once it has started, waiting is.
* ``development_reset`` and ``check_reset`` are the episodes: every episode the
  host starts under the ledger is one entry, a development episode or a check
  of a frozen bundle, and both count toward a ceiling of episodes.
  ``collection_reset`` is a reset in which no program of a role runs (a look
  at a start): it is recorded and counted by itself, is held to the
  authorization, the window and the end like everything else, and is no
  episode of the ceiling, as it was none of a round's.
* ``campaign_closed`` is the entry of the end: after it nothing starts.

A limit that is ``None`` refuses nothing. One that is a number binds as the
earlier forms did: a session whose estimate does not fit what is left of a
token ceiling is refused before it starts and a running one is stopped at the
ceiling; no episode starts once the ceiling of episodes is reached; nothing
starts after the end of the window. What was used is counted whatever the
limits are (:meth:`UsageLedger.usage_between`).
"""

from __future__ import annotations

import json
import os
import time
import uuid
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from friday_agent.campaign import is_own, validate_campaign

SCHEMA = 1
USAGE_FIELDS = ("input_tokens", "cache_creation_input_tokens", "output_tokens", "cache_read_input_tokens")
_MODEL_USAGE_FIELDS = {
    "input_tokens": "inputTokens",
    "cache_creation_input_tokens": "cacheCreationInputTokens",
    "output_tokens": "outputTokens",
    "cache_read_input_tokens": "cacheReadInputTokens",
}
PHASES = ("rehearsal", "development", "confirmation", "report")
STAGES = ("frozen_checks", "final_report")  # the stages after development that have a window of their own
# How a session can end, as the launcher tells it.
STATUSES = (
    "ok",
    "error",
    "timeout",
    "stopped_at_allowance",
    "stopped_before_allowance",  # by a margin the request named: the allowance was not crossed (framework 0.18.0)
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


# Framework 0.38.0 (the continuation of 2026-12-02, PROJECT.md D93): the terms of a round that the first session of any
# role opens. Every earlier round names the Actor's first session or a reset, and is opened by nothing else.
# Framework 0.41.0 (the user's instruction of 2026-12-03, PROJECT.md D97: "There is no new token ceiling for this scoped
# three-task pilot. The task, revision, trial and candidate limits above bound the work."): what a session of a scoped
# account may still be charged, as a count. It is no ceiling: it is the number the arithmetic of a launcher is given where
# an account has none (a running session is still stopped at its own allowance, :mod:`friday_agent.roles`).
UNBOUNDED_TOKENS = 10**12
# Framework 0.48.0: the entries that are episodes, a development episode and a check of a frozen bundle. In the ledger of a campaign
# of its own every episode the host starts is one of them, and both count toward a ceiling of episodes.
EPISODE_ENTRIES = ("development_reset", "check_reset")
COLLECTION_ENTRY = "collection_reset"      # a reset in which no program of a role runs (a look at a start): recorded, and no episode of a ceiling
ANY_SESSION_OPENS_THE_ROUND = "earlier_of_first_session_or_development_reset_after_readiness_checkpoint"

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


def _plan(working_plan: Any) -> tuple[int, int] | None:
    """The formal plan and the diagnostic reserve a campaign names, as two counts; ``None`` when it names none."""
    if working_plan is None:
        return None
    return working_plan["formal_tokens"], working_plan["diagnostic_reserve_tokens"]


class UsageLedger:
    """The ledger file of one cycle. Every change is one appended line."""

    def __init__(
        self,
        path: Path,
        entries: list[dict[str, Any]],
        clock: Callable[[], float],
        rehearsals_of_campaign: int,
        window_s: float,
        allowance_of_campaign: int | None = None,
        rounds_of_campaign: Mapping[int, Mapping[str, Any]] | None = None,
        stages_of_campaign: Mapping[str, float] | None = None,
        amendments_of_campaign: tuple[tuple[int, int], ...] | None = None,
        report_at_of_campaign: int | None = None,
        plan_of_campaign: tuple[int, int] | None = None,
        scopes_of_campaign: Mapping[str, Mapping[str, Any]] | None = None,
        limits_of_campaign: Mapping[str, Any] | None = None,
    ) -> None:
        self.path = path
        self._entries = entries
        self._clock = clock
        self._rehearsals_of_campaign = rehearsals_of_campaign
        self._window_s = window_s
        self._allowance_of_campaign = allowance_of_campaign
        self._rounds_of_campaign = dict(rounds_of_campaign or {})
        self._stages_of_campaign = dict(stages_of_campaign or {})
        # The steps by which the campaign's allowance was raised, (from, to); None: one step to the campaign's number.
        self._amendments_of_campaign = amendments_of_campaign
        # The cumulative use at which the user asked to be told again; None: no such number. It refuses nothing.
        self._report_at_of_campaign = report_at_of_campaign
        # (formal tokens, diagnostic reserve tokens) of the cumulative count (framework 0.32.0); None: no plan, no reserve.
        self._plan_of_campaign = plan_of_campaign
        # The scoped accounts the campaign names (framework 0.41.0), by name; one that is not named cannot be registered.
        self._scopes_of_campaign = dict(scopes_of_campaign or {})
        # The three limits of a campaign of its own (framework 0.48.0: tokens, episodes, hours; each a number or None); None: the
        # ledger of the approved W0 configuration, which is read by every rule above as it always was.
        self._limits_of_campaign = None if limits_of_campaign is None else dict(limits_of_campaign)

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
        # Framework 0.48.0: a campaign of its own names its three limits, and each may be None.
        own = dict(campaign["limits"]) if is_own(campaign) else None
        hours = campaign["development_clock"]["hours"]
        window_s = None if hours is None else hours * 3600.0
        allowance = campaign["budget"]["shared_tokens"]
        # The numbers the allowance of this campaign has been: a ledger that was opened under an
        # earlier one keeps its first line and takes the amendment as an entry.
        earlier = [amendment["from_tokens"] for amendment in campaign["budget"].get("amendments", ())]
        steps = tuple((amendment["from_tokens"], amendment["to_tokens"]) for amendment in campaign["budget"].get("amendments", ()))
        rounds = {entry["round"]: entry for entry in campaign["development_clock"].get("rounds", ())}
        after = campaign.get("after_development", {})
        stages = {name: float(after[f"{name}_minutes"]) for name in STAGES if f"{name}_minutes" in after}
        head = {
            "entry": "open",
            "schema": SCHEMA,
            "campaign": campaign["campaign"],
            "allowance_tokens": allowance,
            "counting": campaign["budget"]["counting"],
            **({} if own is None else {"limits": own}),
        }
        options = {
            "allowance_of_campaign": allowance,
            "rounds_of_campaign": rounds,
            "stages_of_campaign": stages,
            "amendments_of_campaign": steps,
            "report_at_of_campaign": campaign["budget"].get("report_to_user_at_tokens"),
            "plan_of_campaign": _plan(campaign["budget"].get("working_plan")),
            "scopes_of_campaign": {entry["name"]: entry for entry in campaign["budget"].get("scoped_accounts", ())},
            "limits_of_campaign": own,
        }
        if path.exists():
            with open(path, encoding="utf-8") as stream:
                entries = [json.loads(line) for line in stream if line.strip()]
            same = bool(entries) and all(entries[0].get(key) == head[key] for key in head if key != "allowance_tokens")
            # A ledger of the approved W0 configuration holds no limits in its first line, and one of a campaign of its own does:
            # neither is the ledger of the other, whatever else they share.
            if not same or ("limits" in entries[0]) != (own is not None) or entries[0].get("allowance_tokens") not in (allowance, *earlier):
                raise ValueError(f"{path} is not the ledger of this campaign and its allowance")
            if type(entries[0].get("rehearsals_approved")) is not int:
                raise ValueError(f"{path} does not say how many rehearsals it was opened with")
            return cls(path, entries, clock, approved, window_s, **options)
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        ledger = cls(path, [], clock, approved, window_s, **options)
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
    def allowance_tokens(self) -> int | None:
        """The cumulative allowance: what the ledger was opened with, or what its last amendment raised it to.

        ``None`` in the ledger of a campaign of its own that names no token ceiling (framework 0.48.0)."""
        allowance = self._entries[0]["allowance_tokens"]
        for entry in self._entries:
            if entry["entry"] == "allowance_amendment":
                allowance = entry["to_tokens"]
        return allowance

    def _ends(self) -> list[dict[str, Any]]:
        return [entry for entry in self._entries if entry["entry"] == "session_end"]

    @property
    def spent_tokens(self) -> int:
        """Tokens charged to the allowance by the sessions that ended and could be counted.

        A session of a scoped account (framework 0.41.0, :meth:`register_scope`) is charged to that account and not to
        the allowance: it is no part of this count, and is told under :attr:`scopes`.
        """
        scoped = self._scope_of()
        return sum(entry["budget_tokens"] for entry in self._ends() if entry["budget_tokens"] is not None and entry["session"] not in scoped)

    # ------------------------------------------------------ scoped accounts (framework 0.41.0)
    def _scope_of(self) -> dict[str, str]:
        """By ledger session, the scoped account it was started under (a session of the campaign's own allowance is not in it)."""
        return {entry["session"]: entry["scope"] for entry in self._entries if entry["entry"] == "session_start" and entry.get("scope") is not None}

    @property
    def scopes(self) -> dict[str, dict[str, Any]]:
        """By name, each registered scoped account: what bounds it, and what its sessions were charged."""
        of = self._scope_of()
        found: dict[str, dict[str, Any]] = {}
        for entry in self._entries:
            if entry["entry"] == "scope_registered":
                found[entry["scope"]] = {"ceiling_tokens": entry["ceiling_tokens"], "bounded_by": entry["bounded_by"], "spent_tokens": 0, "sessions": 0, "sessions_not_counted": 0}
            elif entry["entry"] == "scope_ceiling_amendment":
                found[entry["scope"]]["ceiling_tokens"] = entry["to_tokens"]
            elif entry["entry"] == "session_end" and entry["session"] in of:
                found[of[entry["session"]]]["sessions"] += 1
                if entry["budget_tokens"] is None:
                    found[of[entry["session"]]]["sessions_not_counted"] += 1
                else:
                    found[of[entry["session"]]]["spent_tokens"] += entry["budget_tokens"]
        return found

    def register_scope(self, name: str, *, by: str, note: str) -> dict[str, Any]:
        """The operator's entry of a scoped account the campaign names: work the user bounded otherwise than by a token ceiling.

        The user (2026-12-03, PROJECT.md D97): "There is no new token ceiling for this scoped three-task pilot. The
        task, revision, trial and candidate limits above bound the work." A session started under the account is
        recorded like any other, with everything it used, and is charged to the account: the cumulative allowance, the
        working plan and the diagnostic reserve of the campaign are neither drawn on nor consulted for it. Everything
        else of the ledger holds for it as for any session: the development clock, a session that did not end, usage
        that could not be counted, a stop. An account is registered once.
        """
        named = self._scopes_of_campaign.get(name)
        if named is None:
            raise ValueError(f"the campaign names no scoped account `{name}`")
        if name in self.scopes or name in self.diagnostics:
            raise ValueError(f"{name} is already registered")
        if not all(type(text) is str and text.strip() for text in (by, note)):
            raise ValueError("a scoped account is registered with who entered it and where it is recorded")
        return self._append({"entry": "scope_registered", "scope": name, "ceiling_tokens": named.get("ceiling_tokens"), "bounded_by": named["bounded_by"], "by": by, "note": note})

    def amend_scope_ceiling(self, name: str, tokens: int, *, by: str, note: str) -> dict[str, Any]:
        """The operator's entry of a ruling of the user that raises the ceiling of a scoped account (framework 0.42.8).

        Nothing is rewritten or refunded: the entry that registered the account keeps its number and every charge
        stays. The step has to be one the campaign names for this account, from the ceiling the ledger holds now:
        each amendment the user gave is an entry of its own, and a ceiling is only ever raised. An account the user
        gave no ceiling has none to raise.
        """
        account = self.scopes.get(name)
        if account is None:
            raise ValueError(f"{name} is not a registered scoped account")
        now = account["ceiling_tokens"]
        if now is None or type(tokens) is not int or tokens <= now:
            raise ValueError("an amendment raises the ceiling of an account that has one")
        steps = tuple((step["from_tokens"], step["to_tokens"]) for step in self._scopes_of_campaign.get(name, {}).get("amendments", ()))
        if (now, tokens) not in steps:
            raise ValueError("the campaign configuration does not name this amendment of the account")
        if not all(type(text) is str and text.strip() for text in (by, note)):
            raise ValueError("an amendment says who gave it and where it is recorded")
        return self._append({"entry": "scope_ceiling_amendment", "scope": name, "from_tokens": now, "to_tokens": tokens, "charged_before": account["spent_tokens"],
                             "by": by, "note": note, "kept": ["registration", "token_charges", "sessions"]})

    @property
    def remaining_tokens(self) -> int:
        allowance = self.allowance_tokens
        if allowance is None:
            # Framework 0.48.0: a campaign of its own without a token ceiling. As for a scoped account without one, this is no
            # ceiling: it is the count the arithmetic of a launcher and of a cycle's rule is given where there is none.
            return UNBOUNDED_TOKENS
        return allowance - self.spent_tokens

    # ------------------------------------------------------ the plan and the reserve
    def _diagnostic_of(self) -> dict[str, str]:
        """By ledger session, the diagnostic it was started under (a formal session is not in it)."""
        return {
            entry["session"]: entry["diagnostic"]
            for entry in self._entries
            if entry["entry"] == "session_start" and entry.get("diagnostic") is not None
        }

    @property
    def diagnostics(self) -> dict[str, dict[str, Any]]:
        """By name, each registered diagnostic: its allowance, what its sessions were charged, whether its trigger is recorded."""
        of = self._diagnostic_of()
        found: dict[str, dict[str, Any]] = {}
        for entry in self._entries:
            if entry["entry"] == "diagnostic_registered":
                found[entry["diagnostic"]] = {"allowance_tokens": entry["allowance_tokens"], "spent_tokens": 0, "trigger_recorded": False}
            elif entry["entry"] == "diagnostic_trigger":
                found[entry["diagnostic"]]["trigger_recorded"] = True
            elif entry["entry"] == "session_end" and entry["session"] in of and entry["budget_tokens"] is not None:
                found[of[entry["session"]]]["spent_tokens"] += entry["budget_tokens"]
        return found

    @property
    def diagnostic_spent_tokens(self) -> int:
        """Tokens charged by sessions started under a registered diagnostic: what was drawn from the reserve."""
        return sum(diagnostic["spent_tokens"] for diagnostic in self.diagnostics.values())

    @property
    def formal_spent_tokens(self) -> int:
        """Everything charged that no diagnostic was charged: every earlier charge and the formal work."""
        return self.spent_tokens - self.diagnostic_spent_tokens

    @property
    def formal_remaining_tokens(self) -> int | None:
        """What the working plan still holds for formal work; ``None`` when the campaign names no plan."""
        return None if self._plan_of_campaign is None else self._plan_of_campaign[0] - self.formal_spent_tokens

    @property
    def reserve_remaining_tokens(self) -> int | None:
        """What the diagnostic reserve still holds; ``None`` when the campaign names none."""
        return None if self._plan_of_campaign is None else self._plan_of_campaign[1] - self.diagnostic_spent_tokens

    def room_tokens(self, diagnostic: str | None = None) -> int:
        """What a session of this kind may still be charged, the count a running session is stopped at.

        Never more than is left of the authorization. Formal work: no more than the working plan still holds. A
        diagnostic: no more than its registered allowance and the reserve still hold (0 for one that is not
        registered). A ledger whose campaign names no plan gives what is left of the allowance, as before.
        """
        if diagnostic is not None and diagnostic in self.scopes:
            # Framework 0.41.0: an account of its own that the user gave no token ceiling. Nothing of the campaign's allowance is its room.
            ceiling = self.scopes[diagnostic]["ceiling_tokens"]
            return UNBOUNDED_TOKENS if ceiling is None else max(0, int(ceiling) - self.scopes[diagnostic]["spent_tokens"])
        room = self.remaining_tokens
        if self._plan_of_campaign is None:
            return room
        if diagnostic is None:
            return min(room, self._plan_of_campaign[0] - self.formal_spent_tokens)
        registered = self.diagnostics.get(diagnostic)
        own = 0 if registered is None else registered["allowance_tokens"] - registered["spent_tokens"]
        return min(room, self._plan_of_campaign[1] - self.diagnostic_spent_tokens, own)

    def register_diagnostic(self, name: str, *, trigger: str, question: str, allowance_tokens: int, by: str, note: str) -> dict[str, Any]:
        """The operator's entry of one conditional diagnostic, made before the work it may follow.

        The user's decision of 2026-11-26 (PROJECT.md D73): "For each diagnostic, register its trigger, question, and
        allowance, and record which trigger fired before drawing on the reserve." A diagnostic is registered once;
        its allowance is a count within the reserve. Diagnostics are conditional, so their allowances may add up to
        more than the reserve: what is drawn may not.
        """
        if self._plan_of_campaign is None:
            raise ValueError("the campaign names no diagnostic reserve")
        if type(name) is not str or not name.strip():
            raise ValueError("a diagnostic has a name")
        if name in self.diagnostics:
            raise ValueError(f"{name} is already registered")
        if type(allowance_tokens) is not int or not 0 < allowance_tokens <= self._plan_of_campaign[1]:
            raise ValueError("the allowance of a diagnostic is a positive count within the reserve")
        if not all(type(text) is str and text.strip() for text in (trigger, question, by, note)):
            raise ValueError("a diagnostic is registered with its trigger, its question, who entered it and where it is recorded")
        return self._append(
            {"entry": "diagnostic_registered", "diagnostic": name, "trigger": trigger, "question": question,
             "allowance_tokens": allowance_tokens, "by": by, "note": note}
        )

    def record_diagnostic_trigger(self, name: str, *, evidence: str, by: str) -> dict[str, Any]:
        """The operator's entry that the registered trigger of a diagnostic fired, with the record that shows it."""
        if name not in self.diagnostics:
            raise ValueError(f"{name} is not a registered diagnostic")
        if not all(type(text) is str and text.strip() for text in (evidence, by)):
            raise ValueError("a trigger is recorded with its evidence and who entered it")
        return self._append({"entry": "diagnostic_trigger", "diagnostic": name, "evidence": evidence, "by": by})

    def _charging_refusal(self, estimate_tokens: int, diagnostic: str | None) -> list[str]:
        """Why a session of this estimate may not be charged where it says; empty when it may, or when there is no plan."""
        if diagnostic is None:
            formal = self.formal_remaining_tokens
            return ["estimate_beyond_the_formal_plan"] if formal is not None and estimate_tokens > formal else []
        if diagnostic in self.scopes:
            return ["estimate_beyond_the_scoped_account"] if estimate_tokens > self.room_tokens(diagnostic) else []
        registered = self.diagnostics.get(diagnostic)
        if registered is None:
            return [f"diagnostic_not_registered:{diagnostic}"]
        if not registered["trigger_recorded"]:
            return [f"diagnostic_trigger_not_recorded:{diagnostic}"]
        if estimate_tokens > registered["allowance_tokens"] - registered["spent_tokens"]:
            return [f"estimate_beyond_the_allowance_of_the_diagnostic:{diagnostic}"]
        if estimate_tokens > (self.reserve_remaining_tokens or 0):
            return ["estimate_beyond_the_diagnostic_reserve"]
        return []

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
        if self._allowance_of_campaign is not None and self.allowance_tokens != self._allowance_of_campaign:
            # The configuration and the ledger have to say the same before anything more is charged.
            reasons.append("allowance_differs_from_the_campaign")
        if self.allowance_tokens is None:
            pass      # framework 0.48.0: a campaign of its own that names no token ceiling
        elif self.spent_tokens > self.allowance_tokens:
            reasons.append("allowance_overrun")
        elif self.spent_tokens == self.allowance_tokens:
            reasons.append("allowance_used_up")
        if self.own:
            reasons.extend(self.campaign_refusal())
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
        return None if started is None or self._window_s is None else started + self._window_s

    # ------------------------------------------------------------ a further round
    @property
    def _round_entry(self) -> dict[str, Any] | None:
        """The authorization of the latest development round, or None when none was authorized."""
        found = None
        for entry in self._entries:
            if entry["entry"] == "development_round":
                found = entry
        return found

    def _of_round(self, kind: str) -> list[dict[str, Any]]:
        current = self._round_entry
        if current is None:
            return []
        return [entry for entry in self._entries if entry["entry"] == kind and entry.get("round") == current["round"]]

    @property
    def development_round(self) -> int | None:
        current = self._round_entry
        return None if current is None else current["round"]

    @property
    def development_rounds_not_run(self) -> tuple[int, ...]:
        """The rounds of the campaign that were entered as not run (:meth:`record_round_not_run`)."""
        return tuple(entry["round"] for entry in self._entries if entry["entry"] == "development_round_not_run")

    @property
    def _last_round_on_record(self) -> int:
        """The latest round the ledger has an entry of, authorized or entered as not run; the first round has none."""
        return max((self.development_round or 1, *self.development_rounds_not_run))

    @property
    def development_round_ready(self) -> bool:
        return bool(self._of_round("development_round_ready"))

    @property
    def development_round_started_at(self) -> float | None:
        started = self._of_round("development_round_start")
        return started[0]["starts_at"] if started else None

    @property
    def development_round_ends_at(self) -> float | None:
        started = self._of_round("development_round_start")
        return started[0]["ends_at"] if started else None

    @property
    def development_round_resets(self) -> int:
        """The development resets of the authorized round; resets of earlier windows are not counted in it."""
        return len(self._of_round("development_reset"))

    def _start_round(self, reason: str, role: str | None) -> float:
        current = self._round_entry
        assert current is not None
        now = self._clock()
        entry = {
            "entry": "development_round_start",
            "round": current["round"],
            "reason": reason,
            "role": role,
            "starts_at": now,
            "ends_at": now + current["hours"] * 3600.0,
        }
        line = json.dumps({**entry, "time": now}, sort_keys=True, allow_nan=False) + "\n"
        descriptor = os.open(self.path, os.O_WRONLY | os.O_APPEND, 0o600)
        try:
            os.write(descriptor, line.encode("utf-8"))
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        self._entries.append({**entry, "time": now})
        return now

    def _development_refusal(self, role: str | None, now: float) -> tuple[str, ...]:
        """Why nothing of the development phase may start now; ``role`` is None for a reset."""
        if self.own:
            return self.campaign_refusal(now)      # framework 0.48.0: its authorization, its window and its end; no round and no earlier clock
        if self._round_entry is not None:
            # A round was authorized: its checkpoint, its window and its number of episodes bind.
            if not self.development_round_ready:
                return ("development_round_not_declared_ready",)
            ends = self.development_round_ends_at
            if ends is None:
                # Framework 0.38.0: a round whose own terms say so is opened by the first session of any role.
                if role is not None and role != "actor" and self._round_entry.get("starts_at") != ANY_SESSION_OPENS_THE_ROUND:
                    return ("development_round_opens_with_an_actor_session_or_a_reset",)
                return ()
            if now >= ends:
                return ("development_round_over",)
            return ()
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
            **({} if not self.own else {"own_campaign": self.campaign_summary()}),
            "campaign": self._entries[0]["campaign"],
            "allowance_tokens": self.allowance_tokens,
            "spent_tokens": self.spent_tokens,
            "remaining_tokens": self.remaining_tokens,
            "formal_spent_tokens": self.formal_spent_tokens,
            "formal_remaining_tokens": self.formal_remaining_tokens,
            "diagnostic_spent_tokens": self.diagnostic_spent_tokens,
            "reserve_remaining_tokens": self.reserve_remaining_tokens,
            "diagnostics": self.diagnostics,
            "scopes": self.scopes,
            "report_to_user_at_tokens": self._report_at_of_campaign,
            "report_to_user_due": self._report_at_of_campaign is not None and self.spent_tokens >= self._report_at_of_campaign,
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
            "development_round": self.development_round,
            "development_rounds_not_run": list(self.development_rounds_not_run),
            "development_round_ready": self.development_round_ready,
            "development_round_started_at": self.development_round_started_at,
            "development_round_ends_at": self.development_round_ends_at,
            "development_round_resets": self.development_round_resets,
            "stages": {stage: self.stage_window(stage) for stage in self._stages_of_campaign},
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
        if self.own:
            # Framework 0.48.0: in a campaign of its own this is a reset in which no program of a role runs (a look at a start). It is
            # recorded by itself and is no episode of the ceiling, as it was none of a round's; it starts the campaign when it is the first.
            return self._campaign_episode(COLLECTION_ENTRY, reason)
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

    # ------------------------------------------------- the amendments of 2026-11-14
    def amend_allowance(self, tokens: int, *, by: str, note: str) -> dict[str, Any]:
        """The operator's entry of a ruling that raises the cumulative allowance of the cycle.

        Nothing is rewritten or refunded: the first line keeps the number the
        ledger was opened with and every charge stays. The step has to be one
        the campaign configuration names, from the number the ledger holds
        now: each amendment the user gave is an entry of its own, in the
        order it was given, and the allowance is only ever raised.
        """
        if self.own:
            raise ValueError("the limits of a campaign of its own are the ones its ledger was opened with: it names no amendment")
        if type(tokens) is not int or tokens <= self.allowance_tokens:
            raise ValueError("an amendment raises the allowance")
        steps = self._amendments_of_campaign
        if steps is None:
            steps = ((self.allowance_tokens, self._allowance_of_campaign),)
        if (self.allowance_tokens, tokens) not in steps:
            raise ValueError("the campaign configuration does not name this amendment of the allowance")
        if not all(type(text) is str and text.strip() for text in (by, note)):
            raise ValueError("an amendment says who gave it and where it is recorded")
        return self._append(
            {
                "entry": "allowance_amendment",
                "from_tokens": self.allowance_tokens,
                "to_tokens": tokens,
                "charged_before": self.spent_tokens,
                "by": by,
                "note": note,
                "kept": ["first_line", "token_charges", "sessions", "episode_history"],
            }
        )

    def authorize_development_round(self, number: int, *, by: str, note: str) -> dict[str, Any]:
        """The operator's entry of a ruling that authorizes a further development round on the campaign's terms.

        The earlier clock, its window, its resets and every charge stay as
        they are. From this entry on development is bound by the round: its
        readiness checkpoint, its window and its number of episodes.
        """
        terms = self._rounds_of_campaign.get(number)
        if terms is None:
            raise ValueError("the campaign configuration does not name this round")
        if number != self._last_round_on_record + 1:
            raise ValueError("a round is authorized once, and it is the next one")
        if not all(type(text) is str and text.strip() for text in (by, note)):
            raise ValueError("an authorization says who gave it and where it is recorded")
        return self._append(
            {
                "entry": "development_round",
                "round": number,
                "hours": terms["hours"],
                "episodes": terms["development_episodes"],
                "starts_at": terms["starts_at"],
                "by": by,
                "note": note,
                "earlier_window": [self.development_window_started_at, self.development_window_ends_at],
                "kept": ["earlier_clock_and_window", "token_charges", "episode_history"],
            }
        )

    def record_round_not_run(self, number: int, *, by: str, note: str) -> dict[str, Any]:
        """The operator's entry that a round the campaign names is not run; the round after it is then the next one.

        Framework 0.32.0. A round is authorized once and in the campaign's order, so a round whose own terms skip it
        (the paired test of the library "runs only if the released library changed") would stand in the way of every
        later one. The entry says who entered it and where the reason is recorded. Nothing of that round starts: it
        has no checkpoint, no window and no episode, the round in force and its window stay what they were, and
        every charge stays in the ledger. A round entered as not run is not authorized afterwards.
        """
        if self._rounds_of_campaign.get(number) is None:
            raise ValueError("the campaign configuration does not name this round")
        if number != self._last_round_on_record + 1:
            raise ValueError("a round is entered as not run once, and it is the next one")
        if not all(type(text) is str and text.strip() for text in (by, note)):
            raise ValueError("an entry of a round that is not run says who gave it and where it is recorded")
        return self._append(
            {
                "entry": "development_round_not_run",
                "round": number,
                "by": by,
                "note": note,
                "kept": ["earlier_clock_and_window", "token_charges", "episode_history"],
            }
        )

    def declare_round_ready(
        self, *, by: str, note: str, checkpoint: tuple[str, ...], framework_version: str
    ) -> dict[str, Any]:
        """The operator's readiness checkpoint of the authorized round: what was made ready before its window may start."""
        current = self._round_entry
        if current is None:
            raise ValueError("no round is authorized")
        if self.development_round_ready:
            raise ValueError("the round was already declared ready")
        if not checkpoint or not all(type(name) is str and name.strip() for name in checkpoint):
            raise ValueError("a readiness checkpoint names what is ready")
        if not all(type(text) is str and text.strip() for text in (by, note, framework_version)):
            raise ValueError("a readiness checkpoint says who gave it, where it is recorded and for which framework version")
        return self._append(
            {
                "entry": "development_round_ready",
                "round": current["round"],
                "by": by,
                "note": note,
                "checkpoint": list(checkpoint),
                "framework_version": framework_version,
            }
        )

    def _round_reset_refusal(self, now: float) -> tuple[str, ...]:
        current = self._round_entry
        assert current is not None
        refusal = self._development_refusal(None, now)
        if not refusal and self.development_round_resets >= current["episodes"]:
            return ("development_round_episodes_used_up",)
        return refusal

    # ------------------------------------------------------- stages after development
    def stage_window(self, stage: str) -> tuple[float, float] | None:
        """The start and the end of ``stage`` in the present round, or None when it was not entered."""
        entry = self._stage_entry(stage)
        return None if entry is None else (entry["starts_at"], entry["ends_at"])

    def _stage_entry(self, stage: str) -> dict[str, Any] | None:
        """The latest start of ``stage`` in the present round: a reopened stage counts from its reopening."""
        number = self.development_round or 1
        found = None
        for entry in self._entries:
            if entry["entry"] == "stage_start" and entry["stage"] == stage and entry["round"] == number:
                found = entry
        return found

    def stage_refusal(self, stage: str) -> tuple[str, ...]:
        """Why nothing of ``stage`` may start now; empty when it may, or when the stage was not entered yet."""
        if self.own:
            # Framework 0.48.0: a campaign of its own names no stage with a window of its own. A check of a frozen bundle is an
            # episode of the campaign, held to its authorization, its window and its ceiling of episodes.
            return self._campaign_episode_refusal(self._clock()) if stage == "frozen_checks" else self.campaign_refusal()
        window = self.stage_window(stage)
        if window is not None and self._clock() >= window[1]:
            return (f"stage_over:{stage}",)
        return ()

    def enter_stage(self, stage: str, *, note: str) -> dict[str, Any]:
        """Enter a stage after development: its window of the campaign's minutes starts now. Entered once per round.

        Framework 0.48.0, in the ledger of a campaign of its own: ``frozen_checks`` is entered by every check of a frozen
        bundle, each of which is one counted episode (``check_reset``); what is returned says the campaign's own window.
        """
        if self.own:
            if stage != "frozen_checks":
                raise ValueError(f"a campaign of its own names no stage {stage!r}")
            if type(note) is not str or not note.strip():
                raise ValueError("entering a stage says what enters it")
            started = self._campaign_episode("check_reset", note)
            return {"entry": "check_reset", "stage": stage, "starts_at": started, "ends_at": self.campaign_ends_at}
        if stage not in self._stages_of_campaign:
            raise ValueError(f"the campaign configuration names no stage {stage!r}")
        number = self.development_round or 1
        entered = self._stage_entry(stage)
        if entered is not None:
            return entered
        if type(note) is not str or not note.strip():
            raise ValueError("entering a stage says what enters it")
        return self._write_stage(stage, number, {"note": note})

    def reopen_stage(self, stage: str, *, by: str, note: str) -> dict[str, Any]:
        """The operator's entry of a ruling that gives an interrupted stage a fresh window, counted from now.

        The first window stays on record as it was; what was charged in it
        stays charged. The stage has to have been entered: a stage that never
        started is entered, not reopened.
        """
        if stage not in self._stages_of_campaign:
            raise ValueError(f"the campaign configuration names no stage {stage!r}")
        entered = self._stage_entry(stage)
        if entered is None:
            raise ValueError("the stage was not entered: there is nothing to reopen")
        if not all(type(text) is str and text.strip() for text in (by, note)):
            raise ValueError("a reopening says who gave it and where it is recorded")
        return self._write_stage(
            stage,
            entered["round"],
            {"note": note, "by": by, "reopened": True, "previous_window": [entered["starts_at"], entered["ends_at"]]},
        )

    def _write_stage(self, stage: str, number: int, more: Mapping[str, Any]) -> dict[str, Any]:
        minutes = self._stages_of_campaign[stage]
        now = self._clock()
        entry = {
            "entry": "stage_start",
            "stage": stage,
            "round": number,
            "minutes": minutes,
            "starts_at": now,
            "ends_at": now + minutes * 60.0,
            **more,
        }
        line = json.dumps({**entry, "time": now}, sort_keys=True, allow_nan=False) + "\n"
        descriptor = os.open(self.path, os.O_WRONLY | os.O_APPEND, 0o600)
        try:
            os.write(descriptor, line.encode("utf-8"))
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        self._entries.append({**entry, "time": now})
        return self._entries[-1]

    def development_reset_refusal(self) -> tuple[str, ...]:
        """Why no reset of the development phase may start now; empty when one may. Nothing is entered."""
        if self.own:
            return self._campaign_episode_refusal(self._clock())
        if self._round_entry is not None:
            return self._round_reset_refusal(self._clock())
        if not self.development_clock_amended and self.development_clock_started_at is None:
            return ()  # the first reset starts the clock
        return self._development_refusal(None, self._clock())

    def start_development_reset(self, reason: str) -> float:
        """Record a reset of the development phase and return when the window started; refuse outside it.

        Without an amendment the first such reset starts the clock, as before.
        After an amendment a reset does not open the window: an actor session does.
        """
        if self.own:
            return self._campaign_episode("development_reset", reason)
        now = self._clock()
        current = self._round_entry
        if current is not None:
            # In an authorized round a reset may be what starts its window, and is counted in it.
            refusal = self._round_reset_refusal(now)
            if refusal:
                raise LedgerRefusal(refusal)
            started = self.development_round_started_at
            if started is None:
                started = self._start_round("first development reset of the round", None)
            self._append({"entry": "development_reset", "reason": reason, "round": current["round"]})
            return started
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
        diagnostic: str | None = None,
    ) -> str:
        """Record that a session is about to start and return its ledger id; refuse when it may not.

        ``diagnostic`` (framework 0.32.0): the registered conditional diagnostic the session belongs to. Its charge
        is drawn from the diagnostic reserve; a session that names none is formal work and is held to the plan.
        """
        if phase not in PHASES:
            raise ValueError(f"phase must be one of {PHASES}")
        if type(estimate_tokens) is not int or estimate_tokens <= 0:
            raise ValueError("estimate_tokens must be a positive integer: a session is estimated before it starts")
        scoped = diagnostic is not None and diagnostic in self.scopes
        reasons = list(self.blocked)
        if scoped:
            # Framework 0.41.0: what is left of the campaign's allowance says nothing about a session of a scoped account.
            reasons = [reason for reason in reasons if reason not in ("allowance_overrun", "allowance_used_up")]
        if not reasons and not scoped and estimate_tokens > self.remaining_tokens:
            reasons.append("estimate_beyond_what_is_left")
        if not reasons:
            reasons.extend(self._charging_refusal(estimate_tokens, diagnostic))
        if not reasons and phase == "development":
            reasons.extend(self._development_refusal(role, self._clock()))
        if not reasons and phase == "report" and "final_report" in self._stages_of_campaign:
            reasons.extend(self.stage_refusal("final_report"))
        if reasons:
            raise LedgerRefusal(tuple(reasons))
        if phase == "report" and "final_report" in self._stages_of_campaign:
            self.enter_stage("final_report", note=f"first report session ({role})")
        if self.own:
            # Framework 0.48.0: the first session after the authorization starts the campaign, whatever its role; no earlier clock is kept.
            if self.campaign_started_at is None:
                self._start_campaign(f"first session of the campaign ({role})", role)
        elif phase == "development" and self._round_entry is not None:
            if self.development_round_started_at is None:
                self._start_round("first actor session of the round" if role == "actor" else "first session of the round", role)
        elif phase == "development":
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
                **({} if diagnostic is None else {"scope": diagnostic} if scoped else {"diagnostic": diagnostic}),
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
        scoped = session in self._scope_of()
        return self._append(
            {
                "entry": "session_end",
                "session": session,
                "status": status,
                "usage": counted,
                "budget_tokens": charged,
                "full_usage_tokens": full,
                "reconciled": bool(reconciled) and charged is not None,
                "overrun_tokens": 0 if scoped or self.allowance_tokens is None else max(0, before + (charged or 0) - self.allowance_tokens),
                "raw": dict(raw),
            }
        )

    # ---------------------------------------------------- a campaign of its own (framework 0.48.0)
    @property
    def own(self) -> bool:
        """Whether this is the ledger of a campaign of its own (:func:`friday_agent.campaign.own_campaign`)."""
        return self._limits_of_campaign is not None

    @property
    def campaign_limits(self) -> dict[str, Any] | None:
        """The three limits of a campaign of its own, each a number or None; None for the ledger of the approved W0 configuration."""
        return None if self._limits_of_campaign is None else dict(self._limits_of_campaign)

    @property
    def campaign_authorized(self) -> bool:
        return self._first("campaign_authorized") is not None

    @property
    def campaign_started_at(self) -> float | None:
        entry = self._first("campaign_start")
        return None if entry is None else entry["starts_at"]

    @property
    def campaign_ends_at(self) -> float | None:
        """The end of the campaign's window; None before the campaign has started, and always when it names no window."""
        entry = self._first("campaign_start")
        return None if entry is None else entry["ends_at"]

    @property
    def campaign_closed(self) -> dict[str, Any] | None:
        return self._first("campaign_closed")

    @property
    def campaign_episodes(self) -> int:
        """The episodes started under this ledger: development episodes and checks of a frozen bundle."""
        return sum(1 for entry in self._entries if entry["entry"] in EPISODE_ENTRIES)

    def authorize_campaign(self, *, by: str, note: str, checkpoint: tuple[str, ...], framework_version: str) -> dict[str, Any]:
        """The operator's entry of the user's authorization of a campaign of its own, with what was made ready before it. Made once.

        Nothing of the campaign starts before it. It starts nothing itself: the campaign starts with its first session
        or its first episode (``campaign_start``), and a window, when the campaign names one, is counted from there.
        """
        if not self.own:
            raise ValueError("this is the ledger of the approved W0 configuration: its work is authorized round by round")
        if self.campaign_authorized:
            raise ValueError("the campaign is authorized: the entry is made once")
        if not checkpoint or not all(type(name) is str and name.strip() for name in checkpoint):
            raise ValueError("an authorization names what was made ready before it")
        if not all(type(text) is str and text.strip() for text in (by, note, framework_version)):
            raise ValueError("an authorization says who entered it, where it is recorded and for which framework version")
        return self._append({"entry": "campaign_authorized", "by": by, "note": note, "checkpoint": list(checkpoint), "framework_version": framework_version, "limits": self.campaign_limits})

    def close_campaign(self, *, by: str, note: str, tasks: int) -> dict[str, Any]:
        """The entry of the end of a campaign of its own: the number of tasks it closed with, and what it used. After it nothing starts."""
        if not self.own:
            raise ValueError("this is the ledger of the approved W0 configuration: it has no end of a campaign of its own")
        if self.campaign_closed is not None:
            raise ValueError("the campaign is closed: the entry is made once")
        if self.open_sessions:
            raise ValueError("a session of the campaign has not ended: the campaign is closed when nothing of it runs")
        if type(tasks) is not int or tasks < 0 or not all(type(text) is str and text.strip() for text in (by, note)):
            raise ValueError("the end of a campaign says how many tasks it closed with, who entered it and by which rule")
        now = self._clock()
        used = self.usage_between(None, None)
        started = self.campaign_started_at
        return self._append({"entry": "campaign_closed", "by": by, "note": note, "tasks": tasks, "usage": used, "started_at": started, "elapsed_s": None if started is None else now - started})

    def campaign_refusal(self, now: float | None = None) -> tuple[str, ...]:
        """Why nothing of a campaign of its own may start now; empty when something may, and for a ledger of the approved W0 configuration."""
        if not self.own:
            return ()
        if self.campaign_closed is not None:
            return ("campaign_closed",)
        if not self.campaign_authorized:
            return ("campaign_not_authorized",)
        ends = self.campaign_ends_at
        if ends is not None and (self._clock() if now is None else now) >= ends:
            return ("campaign_window_over",)
        return ()

    def _campaign_episode_refusal(self, now: float) -> tuple[str, ...]:
        refusal = self.campaign_refusal(now)
        ceiling = (self._limits_of_campaign or {}).get("episodes")
        if not refusal and ceiling is not None and self.campaign_episodes >= ceiling:
            return ("campaign_episodes_used_up",)
        return refusal

    def _start_campaign(self, reason: str, role: str | None) -> float:
        hours = (self._limits_of_campaign or {}).get("hours")
        now = self._clock()
        self._append({"entry": "campaign_start", "reason": reason, "role": role, "starts_at": now, "ends_at": None if hours is None else now + hours * 3600.0})
        return now

    def _campaign_episode(self, kind: str, reason: str) -> float:
        """Record one episode of a campaign of its own and return when the campaign started; refuse outside its authorization, its window and its ceiling of episodes."""
        counted = kind in EPISODE_ENTRIES
        refusal = self._campaign_episode_refusal(self._clock()) if counted else self.campaign_refusal()
        if refusal:
            raise LedgerRefusal(refusal)
        started = self.campaign_started_at
        if started is None:
            started = self._start_campaign("first episode of the campaign" if counted else "first reset of the campaign", None)
        self._append({"entry": kind, "reason": reason, **({"episode": self.campaign_episodes + 1} if counted else {})})
        return started

    def campaign_summary(self) -> dict[str, Any]:
        """What the ledger of a campaign of its own holds of its limits, its authorization, its window and what was used."""
        if not self.own:
            raise ValueError("this is the ledger of the approved W0 configuration")
        started, closed = self.campaign_started_at, self.campaign_closed
        until = closed["time"] if closed is not None else self._clock()
        return {"limits": self.campaign_limits, "authorized": self.campaign_authorized, "started_at": started, "ends_at": self.campaign_ends_at, "closed": closed is not None,
                "episodes": self.campaign_episodes, "elapsed_s": None if started is None else until - started, "refused_now": list(self.campaign_refusal()),
                "usage": self.usage_between(None, None)}

    def usage_between(self, since: float | None, until: float | None) -> dict[str, Any]:
        """What was used between two times (``since`` included, ``until`` not; None: no bound): the sessions that started then, by role, and the episodes.

        Read from the entries, for any ledger; nothing is written. A session belongs to the time it started in, with
        everything it was charged whenever it ended; one the operator settled is counted with the operator's count.
        ``budget_tokens`` is what is counted against a ceiling (no cache reads); ``full_usage_tokens`` adds them.
        """
        def inside(entry: Mapping[str, Any]) -> bool:
            return (since is None or entry["time"] >= since) and (until is None or entry["time"] < until)

        ends: dict[str, list[dict[str, Any]]] = {}
        for entry in self._ends():
            ends.setdefault(entry["session"].split(":")[0], []).append(entry)
        roles: dict[str, dict[str, int]] = {}
        for entry in self._entries:
            if entry["entry"] != "session_start" or not inside(entry):
                continue
            told = roles.setdefault(entry["role"], {"sessions": 0, "budget_tokens": 0, "full_usage_tokens": 0, "not_ended": 0, "not_counted": 0})
            told["sessions"] += 1
            counted = [end for end in ends.get(entry["session"], ()) if end["budget_tokens"] is not None]
            if entry["session"] not in ends:
                told["not_ended"] += 1
            elif not counted:
                told["not_counted"] += 1
            told["budget_tokens"] += sum(end["budget_tokens"] for end in counted)
            told["full_usage_tokens"] += sum(end["full_usage_tokens"] for end in counted)
        episodes = {kind: sum(1 for entry in self._entries if entry["entry"] == kind and inside(entry)) for kind in EPISODE_ENTRIES}
        return {"from": since, "until": until, "sessions": sum(told["sessions"] for told in roles.values()), "by_role": {role: roles[role] for role in sorted(roles)},
                "budget_tokens": sum(told["budget_tokens"] for told in roles.values()), "full_usage_tokens": sum(told["full_usage_tokens"] for told in roles.values()),
                "episodes": {"development": episodes["development_reset"], "checks": episodes["check_reset"], "all": sum(episodes.values())},
                # A reset in which no program of a role ran (a look at a start): counted by itself, and no episode.
                "collection_resets": sum(1 for entry in self._entries if entry["entry"] == COLLECTION_ENTRY and inside(entry))}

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
                "overrun_tokens": 0 if self.allowance_tokens is None else max(0, self.spent_tokens + budget_tokens(counted) - self.allowance_tokens),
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
