"""The shared usage ledger: one allowance for the cycle, counted without cache reads."""

from __future__ import annotations

import copy
import json
import os
import stat
from pathlib import Path

import pytest

from friday_agent.campaign import load_campaign
from friday_agent.ledger import (
    LedgerRefusal,
    UsageIncomplete,
    UsageLedger,
    budget_tokens,
    full_usage_tokens,
    normal_usage,
    record_implementation_usage,
    usage_of_models,
)
from support import permissive_umask

CAMPAIGN = load_campaign(Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
ALLOWANCE = CAMPAIGN["budget"]["shared_tokens"]  # the cumulative limit the campaign names now
FORMAL = CAMPAIGN["budget"]["working_plan"]["formal_tokens"]  # what formal work is planned against (framework 0.32.0)
MODEL = "claude-opus-5-5"


def _usage(inp=100, created=20, out=30, read=1000) -> dict:
    return {
        "input_tokens": inp,
        "cache_creation_input_tokens": created,
        "output_tokens": out,
        "cache_read_input_tokens": read,
    }


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        self.now += 1.0
        return self.now


def _ledger(tmp_path, **options) -> UsageLedger:
    return UsageLedger.open(tmp_path / "host_only" / "ledger.jsonl", campaign=CAMPAIGN, clock=Clock(), **options)


def _session(ledger, *, phase="rehearsal", role="actor", estimate=50_000, usage=None, status="ok", reconciled=True):
    session = ledger.start_session(
        role=role, phase=phase, model=MODEL, effort="xhigh", estimate_tokens=estimate, claude_code_version="2.1.323"
    )
    return ledger.end_session(
        session, status=status, usage=_usage() if usage is None else usage, reconciled=reconciled, raw={"note": "raw"}
    )


# ---------------------------------------------------------------------------- counting
def test_cache_reads_are_not_charged_and_are_kept():
    usage = _usage(inp=100, created=20, out=30, read=1000)

    assert budget_tokens(usage) == 150
    assert full_usage_tokens(usage) == 1150


@pytest.mark.parametrize("missing", ["input_tokens", "cache_creation_input_tokens", "output_tokens", "cache_read_input_tokens"])
def test_a_missing_field_is_not_a_zero(missing):
    usage = _usage()
    del usage[missing]

    with pytest.raises(UsageIncomplete, match=missing):
        normal_usage(usage)
    with pytest.raises(UsageIncomplete):
        budget_tokens(usage)


@pytest.mark.parametrize("value", [None, -1, 1.5, "100", True])
def test_a_field_that_is_not_a_count_is_refused(value):
    with pytest.raises(UsageIncomplete):
        normal_usage({**_usage(), "output_tokens": value})
    with pytest.raises(UsageIncomplete):
        normal_usage(None)


def test_the_usage_of_a_session_is_the_sum_over_the_models_it_called():
    per_model = {
        MODEL: {"inputTokens": 100, "outputTokens": 30, "cacheReadInputTokens": 1000, "cacheCreationInputTokens": 20, "costUSD": 0.5},
        "claude-haiku-5-5": {"inputTokens": 7, "outputTokens": 3, "cacheReadInputTokens": 0, "cacheCreationInputTokens": 0},
    }

    assert usage_of_models(per_model) == _usage(inp=107, created=20, out=33, read=1000)
    with pytest.raises(UsageIncomplete):
        usage_of_models({})
    with pytest.raises(UsageIncomplete, match="outputTokens"):
        usage_of_models({MODEL: {"inputTokens": 1, "cacheReadInputTokens": 0, "cacheCreationInputTokens": 0}})


# -------------------------------------------------------------------------- the ledger
def test_a_new_ledger_carries_the_allowance_of_the_campaign(tmp_path):
    with permissive_umask():
        ledger = _ledger(tmp_path)
        _session(ledger)

    assert ledger.allowance_tokens == 41_350_000  # the cumulative authorization since the amendment of 2026-12-03
    assert (ledger.spent_tokens, ledger.remaining_tokens, ledger.blocked) == (150, 41_350_000 - 150, ())
    head = json.loads(ledger.path.read_text().splitlines()[0])
    assert head["entry"] == "open" and head["counting"] == "cache_reads_excluded"
    assert head["campaign"] == "w0-first-drawer" and head["rehearsals_approved"] == 2
    assert stat.S_IMODE(os.stat(ledger.path).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(ledger.path.parent).st_mode) == 0o700


def test_sessions_of_every_role_and_phase_draw_on_the_one_allowance(tmp_path):
    ledger = _ledger(tmp_path)

    _session(ledger, phase="rehearsal", role="actor")
    _session(ledger, phase="development", role="verifier", usage=_usage(inp=1000, created=0, out=500, read=9))
    _session(ledger, phase="report", role="final_report", usage=_usage(inp=10, created=0, out=5, read=0))

    assert ledger.spent_tokens == 150 + 1500 + 15
    assert ledger.remaining_tokens == 41_350_000 - 1665
    summary = ledger.summary()
    # The report the user asked for at about 9,000,000 is not due, and the summary says at which number it will be.
    assert (summary["report_to_user_at_tokens"], summary["report_to_user_due"]) == (9_000_000, False)
    assert summary["sessions"] == 3 and summary["full_usage_tokens"] == 1150 + 1509 + 15
    assert summary["blocked"] == [] and summary["sessions_not_reconciled"] == []


def test_the_ledger_is_what_its_file_says_when_it_is_opened_again(tmp_path):
    first = _ledger(tmp_path)
    _session(first)
    _session(first, usage=_usage(inp=5, created=5, out=5, read=5))

    again = _ledger(tmp_path)

    assert again.spent_tokens == first.spent_tokens == 165
    assert again.entries == first.entries
    assert len(first.path.read_text().splitlines()) == 5  # open, and a start and an end for each session


def test_a_ledger_of_another_allowance_or_campaign_is_not_opened(tmp_path):
    ledger = _ledger(tmp_path)
    lines = ledger.path.read_text().splitlines()
    head = json.loads(lines[0])

    # 2,000,000 is the number this campaign had before its amendment: a ledger opened under it is this campaign's.
    for change in ({"allowance_tokens": 4_000_000}, {"allowance_tokens": 1_000_000}, {"campaign": "other"}, {"counting": "all_tokens"}):
        ledger.path.write_text("\n".join([json.dumps({**head, **change}), *lines[1:]]) + "\n")
        with pytest.raises(ValueError, match="not the ledger of this campaign"):
            _ledger(tmp_path)
    ledger.path.write_text("")
    with pytest.raises(ValueError):
        _ledger(tmp_path)


def test_a_ledger_is_opened_for_the_approved_configuration_only(tmp_path):
    changed = copy.deepcopy(CAMPAIGN)
    changed["budget"]["shared_tokens"] = 4_000_000

    with pytest.raises(ValueError, match="budget.shared_tokens"):
        UsageLedger.open(tmp_path / "ledger.jsonl", campaign=changed)
    assert not (tmp_path / "ledger.jsonl").exists()


def test_lines_are_appended_and_never_rewritten(tmp_path):
    ledger = _ledger(tmp_path)
    _session(ledger)
    before = ledger.path.read_bytes()

    _session(ledger)

    assert ledger.path.read_bytes().startswith(before)


# ----------------------------------------------------------------- what may not start
def test_a_session_whose_estimate_does_not_fit_is_not_started(tmp_path):
    ledger = _ledger(tmp_path)
    _session(ledger, usage=_usage(inp=FORMAL - 100_000, created=0, out=0, read=0))

    with pytest.raises(LedgerRefusal) as refused:
        ledger.start_session(
            role="actor", phase="development", model=MODEL, effort="xhigh", estimate_tokens=100_001, claude_code_version=None
        )

    # Since framework 0.32.0 a formal session is held to the working plan, which lies below the authorization; the
    # authorization itself is what refuses in `test_the_charges_of_the_round_draw_on_the_same_balance`.
    assert refused.value.reasons == ("estimate_beyond_the_formal_plan",)
    assert ledger.open_sessions == ()
    # What fits may still start: the allowance is not cut into equal parts.
    _session(ledger, estimate=100_000, usage=_usage(inp=10, created=0, out=0, read=0))


@pytest.mark.parametrize("estimate", [0, -5, None, 1.5, "50000", True])
def test_a_session_is_not_started_without_an_estimate(tmp_path, estimate):
    ledger = _ledger(tmp_path)

    with pytest.raises(ValueError, match="estimate"):
        ledger.start_session(
            role="actor", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=estimate, claude_code_version=None
        )


def test_the_session_that_crosses_the_allowance_is_recorded_as_an_overrun_and_nothing_starts_after_it(tmp_path):
    ledger = _ledger(tmp_path)
    _session(ledger, usage=_usage(inp=FORMAL - 1_000, created=0, out=0, read=0))

    # A session estimated within the plan that uses far more than it estimated: through the reserve and past the authorization.
    entry = _session(ledger, estimate=1_000, usage=_usage(inp=ALLOWANCE - FORMAL + 2_500, created=0, out=0, read=0))

    assert entry["overrun_tokens"] == 1_500
    assert ledger.remaining_tokens == -1_500
    assert ledger.blocked == ("allowance_overrun",)
    with pytest.raises(LedgerRefusal):
        _session(ledger, estimate=1)


def test_an_allowance_that_is_used_up_exactly_starts_nothing_more(tmp_path):
    ledger = _ledger(tmp_path)
    entry = _session(ledger, usage=_usage(inp=ALLOWANCE, created=0, out=0, read=5))

    assert entry["overrun_tokens"] == 0 and ledger.blocked == ("allowance_used_up",)


def test_one_session_at_a_time(tmp_path):
    ledger = _ledger(tmp_path)
    session = ledger.start_session(
        role="actor", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=10, claude_code_version=None
    )

    with pytest.raises(LedgerRefusal) as refused:
        _session(ledger)

    assert refused.value.reasons == (f"session_not_ended:{session}",)
    # Also after the process that started it is gone: the file says that it never ended.
    with pytest.raises(LedgerRefusal):
        _session(_ledger(tmp_path))


@pytest.mark.parametrize("status", ["limit_reached", "auth_failed", "model_mismatch", "effort_mismatch", "extra_usage"])
def test_a_limit_an_expired_login_another_model_or_effort_or_paid_extra_usage_stops_the_cycle(tmp_path, status):
    ledger = _ledger(tmp_path)
    entry = _session(ledger, status=status)

    assert ledger.blocked == (f"stopped:{status}:{entry['session']}",)
    assert ledger.spent_tokens == 150  # what was used until then is kept and counted
    with pytest.raises(LedgerRefusal):
        _session(ledger)

    ledger.resume(by="operator", note="the limit was reset; same route, same model")

    assert ledger.blocked == ()
    assert ledger.entries[-1]["entry"] == "resumed" and ledger.entries[-1]["by"] == "operator"
    _session(ledger)


@pytest.mark.parametrize("status", ["ok", "error", "timeout", "stopped_at_allowance", "failed_to_start"])
def test_other_endings_do_not_stop_the_cycle(tmp_path, status):
    ledger = _ledger(tmp_path)
    _session(ledger, status=status)

    assert ledger.blocked == ()
    with pytest.raises(ValueError, match="not stopped"):
        ledger.resume(by="operator", note="nothing to resume")


def test_a_usage_that_cannot_be_counted_blocks_until_the_operator_settles_it(tmp_path):
    ledger = _ledger(tmp_path)
    broken = _usage()
    del broken["cache_creation_input_tokens"]
    entry = _session(ledger, usage=broken)

    assert entry["budget_tokens"] is None and entry["reconciled"] is False
    assert ledger.spent_tokens == 0
    assert ledger.blocked == (f"usage_not_counted:{entry['session']}",)
    with pytest.raises(LedgerRefusal):
        _session(ledger)

    ledger.settle(entry["session"], by="operator", note="from the client's usage display", usage=_usage(inp=400, created=0, out=100, read=0))

    assert ledger.blocked == () and ledger.spent_tokens == 500
    assert ledger.summary()["sessions_not_reconciled"] == [entry["session"], f"{entry['session']}:settled"]
    with pytest.raises(ValueError):
        ledger.settle(entry["session"] + "x", by="operator", note="", usage=_usage())


def test_a_session_without_any_usage_record_is_not_counted_as_free(tmp_path):
    ledger = _ledger(tmp_path)
    entry = _session(ledger, status="failed_to_start", usage={})

    assert entry["budget_tokens"] is None
    assert ledger.blocked == (f"usage_not_counted:{entry['session']}",)


def test_usage_added_up_from_the_stream_is_counted_and_marked_as_not_reconciled(tmp_path):
    ledger = _ledger(tmp_path)
    entry = _session(ledger, status="timeout", reconciled=False)

    assert entry["budget_tokens"] == 150 and entry["reconciled"] is False
    assert ledger.summary()["sessions_not_reconciled"] == [entry["session"]]
    assert ledger.blocked == ()


def test_what_a_session_reported_is_kept_as_it_came(tmp_path):
    ledger = _ledger(tmp_path)
    session = ledger.start_session(
        role="verifier", phase="development", model=MODEL, effort="xhigh", estimate_tokens=10, claude_code_version="2.1.323"
    )
    raw = {"modelUsage": {MODEL: {"inputTokens": 1}}, "total_cost_usd": 0.25, "init": {"model": MODEL, "tools": ["Read"]}}

    ledger.end_session(session, status="ok", usage=_usage(), reconciled=True, raw=raw)

    start, end = _ledger(tmp_path).entries[-2:]
    assert start["entry"] == "development_clock_start" or start["entry"] == "session_start"
    started = [entry for entry in ledger.entries if entry["entry"] == "session_start"][0]
    assert (started["role"], started["phase"], started["model_requested"], started["effort_requested"]) == (
        "verifier", "development", MODEL, "xhigh",
    )
    assert started["claude_code_version"] == "2.1.323"
    assert end["raw"] == raw and end["usage"] == _usage()


def test_a_session_is_ended_once_with_a_known_status(tmp_path):
    ledger = _ledger(tmp_path)
    session = ledger.start_session(
        role="actor", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=10, claude_code_version=None
    )

    with pytest.raises(ValueError, match="status"):
        ledger.end_session(session, status="fine", usage=_usage(), reconciled=True, raw={})
    with pytest.raises(ValueError, match="phase"):
        ledger.start_session(role="actor", phase="warmup", model=MODEL, effort="xhigh", estimate_tokens=1, claude_code_version=None)
    ledger.end_session(session, status="ok", usage=_usage(), reconciled=True, raw={})
    with pytest.raises(ValueError, match="still open"):
        ledger.end_session(session, status="ok", usage=_usage(), reconciled=True, raw={})


# ------------------------------------------------------------- rehearsal and the clock
def test_the_rehearsals_of_the_campaign_can_be_started_and_not_one_more(tmp_path):
    ledger = _ledger(tmp_path)

    ledger.start_rehearsal("first rehearsal")
    ledger.start_rehearsal("second rehearsal")

    assert (ledger.rehearsals_started(), ledger.rehearsals_approved) == (2, 2)
    assert ledger.summary()["rehearsals_approved"] == 2
    with pytest.raises(LedgerRefusal) as refused:
        ledger.start_rehearsal("a third one")
    assert refused.value.reasons == ("rehearsal_already_used",)
    with pytest.raises(LedgerRefusal):
        _ledger(tmp_path).start_rehearsal("after a restart")


def _opened_with_one(tmp_path) -> Path:
    """A ledger as the cycle's own was on 2026-11-13: opened when one rehearsal was approved, and that one run."""
    path = tmp_path / "host_only" / "ledger.jsonl"
    path.parent.mkdir()
    head = {
        "entry": "open",
        "schema": 1,
        "campaign": "w0-first-drawer",
        "allowance_tokens": 2_000_000,
        "counting": "cache_reads_excluded",
        "rehearsals_approved": 1,
        "time": 1.0,
    }
    started = {"entry": "rehearsal_start", "note": "the first rehearsal", "time": 2.0}
    path.write_text(json.dumps(head) + "\n" + json.dumps(started) + "\n")
    return path


def test_a_further_rehearsal_needs_the_configuration_and_the_operators_entry_in_the_ledger(tmp_path):
    path = _opened_with_one(tmp_path)
    ledger = UsageLedger.open(path, campaign=CAMPAIGN, clock=Clock())

    # The configuration approves two; the ledger still holds one: nothing starts on one of them alone.
    assert (ledger.rehearsals_approved, ledger.rehearsals_started()) == (1, 1)
    assert ledger.rehearsal_refusal() == ("rehearsal_approval_differs_from_the_campaign",)
    with pytest.raises(LedgerRefusal) as refused:
        ledger.start_rehearsal("a second one")
    assert refused.value.reasons == ("rehearsal_approval_differs_from_the_campaign",)
    # Sessions of other phases are not held up by it. (The ledger was opened under the allowance of that
    # day and waits for the amendments of 2026-11-14 and 2026-11-15 as well; those are further entries of the operator.)
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(3_000_000, by="operator", note="the user, 2026-11-14 about 00:55, item 4")
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(4_500_000, by="operator", note="the user, 2026-11-14 about 17:30, item 1")
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(5_000_000, by="operator", note="the user, 2026-11-15 about 02:35, item 2")
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(6_000_000, by="operator", note="the user, 2026-11-15 09:49, item 8")
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(10_000_000, by="operator", note="the user, 2026-11-15 about 19:28, item 1")
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(15_000_000, by="operator", note="the user, 2026-11-19 about 23:50, the second decision")
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(17_000_000, by="operator", note="the user, 2026-11-25 about 12:50, item 5")
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(20_000_000, by="operator", note="the user, 2026-11-25 about 23:28, decision 1")
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(28_000_000, by="operator", note="the user, 2026-11-26 23:39, decision 4")
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(32_000_000, by="operator", note="the user, 2026-11-27, the answer on the budget rule")
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(33_000_000, by="operator", note="the user, 2026-11-29, the approved cumulative ceiling")
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(35_000_000, by="operator", note="the user, 2026-11-30 22:12, decision 1")
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(36_750_000, by="operator", note="the user, 2026-12-02 13:42, the ceiling of the continuation")
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ledger.amend_allowance(41_350_000, by="operator", note="the user, 2026-12-03 11:23, decision 4")
    assert ledger.blocked == ()

    ledger.approve_rehearsals(2, by="operator", note="the user, 2026-11-13: '2. Do it'")

    assert ledger.rehearsals_approved == 2 and ledger.rehearsal_refusal() == ()
    entry = ledger.entries[-1]
    assert (entry["entry"], entry["count"], entry["by"], entry["note"]) == (
        "rehearsals_approved",
        2,
        "operator",
        "the user, 2026-11-13: '2. Do it'",
    )
    ledger.start_rehearsal("the second rehearsal")
    assert ledger.rehearsals_started() == 2
    with pytest.raises(LedgerRefusal) as refused:
        ledger.start_rehearsal("a third one")
    assert refused.value.reasons == ("rehearsal_already_used",)
    # The file says the same after a restart, and its first line was not rewritten.
    again = UsageLedger.open(path, campaign=CAMPAIGN, clock=Clock())
    assert (again.rehearsals_approved, again.rehearsals_started()) == (2, 2)
    assert json.loads(path.read_text().splitlines()[0])["rehearsals_approved"] == 1


@pytest.mark.parametrize(
    ("count", "by", "note"),
    [
        (1, "operator", "the same number"),
        (0, "operator", "a lower number"),
        (3, "operator", "more than the configuration approves"),
        (True, "operator", "a truth value"),
        (2.0, "operator", "not a whole number"),
        (2, "", "nobody"),
        (2, "operator", "  "),
        (2, None, "nobody"),
    ],
    ids=["same", "lower", "beyond-the-campaign", "truth-value", "float", "no-one", "no-source", "none"],
)
def test_an_approval_raises_the_number_to_that_of_the_campaign_and_says_who_gave_it(tmp_path, count, by, note):
    ledger = UsageLedger.open(_opened_with_one(tmp_path), campaign=CAMPAIGN, clock=Clock())

    with pytest.raises(ValueError):
        ledger.approve_rehearsals(count, by=by, note=note)

    assert ledger.rehearsals_approved == 1 and len(ledger.entries) == 2


def test_an_approval_that_the_ledger_already_holds_is_not_entered_again(tmp_path):
    ledger = UsageLedger.open(_opened_with_one(tmp_path), campaign=CAMPAIGN, clock=Clock())
    ledger.approve_rehearsals(2, by="operator", note="the user, 2026-11-13")

    with pytest.raises(ValueError, match="raises the number"):
        ledger.approve_rehearsals(2, by="operator", note="the same approval, a second time")

    assert [entry["entry"] for entry in ledger.entries].count("rehearsals_approved") == 1
    with pytest.raises(ValueError, match="raises the number"):
        _ledger(tmp_path / "new").approve_rehearsals(2, by="operator", note="a ledger opened with two")


def test_a_ledger_that_holds_more_rehearsals_than_the_campaign_starts_none(tmp_path):
    path = _opened_with_one(tmp_path)
    lines = path.read_text().splitlines()
    lines[0] = lines[0].replace('"rehearsals_approved": 1', '"rehearsals_approved": 5')
    path.write_text("\n".join(lines) + "\n")

    ledger = UsageLedger.open(path, campaign=CAMPAIGN, clock=Clock())

    assert ledger.rehearsal_refusal() == ("rehearsal_approval_differs_from_the_campaign",)


@pytest.mark.parametrize("value", ['"1"', "true", "null", "1.0"])
def test_a_ledger_that_does_not_say_how_many_rehearsals_it_was_opened_with_is_not_opened(tmp_path, value):
    path = _opened_with_one(tmp_path)
    path.write_text(path.read_text().replace('"rehearsals_approved": 1', f'"rehearsals_approved": {value}'))

    with pytest.raises(ValueError, match="how many rehearsals"):
        UsageLedger.open(path, campaign=CAMPAIGN, clock=Clock())


def test_a_rehearsal_is_charged_to_the_allowance_and_does_not_start_the_development_clock(tmp_path):
    ledger = _ledger(tmp_path)
    ledger.start_rehearsal("rehearsal")

    _session(ledger, phase="rehearsal")
    _session(ledger, phase="report")

    assert ledger.spent_tokens == 300
    assert ledger.development_clock_started_at is None


def test_the_development_clock_starts_at_the_first_development_session_or_reset_and_only_once(tmp_path):
    ledger = _ledger(tmp_path)
    _session(ledger, phase="rehearsal")
    assert ledger.development_clock_started_at is None

    _session(ledger, phase="development")
    started = ledger.development_clock_started_at
    _session(ledger, phase="development")
    again = ledger.start_development_clock("first development reset")

    assert started is not None and again == started == ledger.development_clock_started_at
    assert [entry["entry"] for entry in ledger.entries].count("development_clock_start") == 1
    assert _ledger(tmp_path).development_clock_started_at == started


def test_a_development_reset_can_start_the_clock_before_any_session(tmp_path):
    ledger = _ledger(tmp_path)

    started = ledger.start_development_clock("first development reset")
    _session(ledger, phase="development")

    assert ledger.development_clock_started_at == started
    assert ledger.entries[1]["reason"] == "first development reset"


def test_a_refused_session_does_not_start_the_development_clock(tmp_path):
    ledger = _ledger(tmp_path)

    with pytest.raises(LedgerRefusal):
        ledger.start_session(
            role="actor", phase="development", model=MODEL, effort="xhigh", estimate_tokens=ALLOWANCE + 1, claude_code_version=None
        )

    assert ledger.development_clock_started_at is None


# ------------------------------------------------------- the implementation model's usage
def test_the_usage_of_the_implementation_model_is_recorded_apart(tmp_path):
    ledger = _ledger(tmp_path)
    path = tmp_path / "host_only" / "implementation-usage.jsonl"

    with permissive_umask():
        record_implementation_usage(path, model="claude-fable-5-2", effort="max", source="the client's usage display", usage=None)
        record_implementation_usage(path, model="claude-fable-5-2", effort="max", source="the client's usage display", usage=_usage())

    lines = [json.loads(line) for line in path.read_text().splitlines()]
    assert [line["entry"] for line in lines] == ["implementation_usage"] * 2
    assert lines[1]["usage"] == _usage() and lines[0]["usage"] is None
    assert ledger.spent_tokens == 0 and len(ledger.entries) == 1  # nothing of it in the experimental ledger
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600


# ------------------------------------------------------- the amended development clock (D41, item 4)
def _amended(tmp_path):
    """A ledger whose clock was started by a collection reset and then amended, as on 2026-11-13."""
    ledger = _ledger(tmp_path)
    _session(ledger, phase="rehearsal")
    original = ledger.start_development_clock("first development reset: plan drawer-collection")
    ledger.amend_development_clock(by="user", note="the user's instruction of 2026-11-13, item 4")
    return ledger, original


def _ready(ledger):
    ledger.declare_interfaces_ready(
        by="Agent A", note="A-0054", interfaces=("trajectory export", "camera inputs"), framework_version="0.4.0"
    )


def test_an_amendment_keeps_the_original_clock_start_and_opens_no_window(tmp_path):
    ledger, original = _amended(tmp_path)
    before = [entry for entry in ledger.entries if entry["entry"] != "development_clock_amendment"]
    assert ledger.development_clock_started_at == original
    assert [entry["entry"] for entry in before].count("development_clock_start") == 1
    amendment = ledger.entries[-1]
    assert amendment["entry"] == "development_clock_amendment" and amendment["original_start"] == original
    assert amendment["by"] == "user" and "2026-11-13" in amendment["note"]
    assert ledger.development_clock_amended is True
    assert ledger.development_window_started_at is None and ledger.development_window_ends_at is None


def test_an_amendment_changes_no_charge_and_no_earlier_entry(tmp_path):
    ledger = _ledger(tmp_path)
    _session(ledger, phase="rehearsal")
    ledger.start_development_clock("first development reset")
    spent, earlier = ledger.spent_tokens, [dict(entry) for entry in ledger.entries]
    ledger.amend_development_clock(by="user", note="item 4")
    assert ledger.spent_tokens == spent and spent > 0
    assert [dict(entry) for entry in ledger.entries[: len(earlier)]] == earlier
    assert ledger.summary()["sessions"] == 1


def test_an_amendment_is_entered_once_and_says_who_gave_it_and_where(tmp_path):
    ledger, _ = _amended(tmp_path)
    with pytest.raises(ValueError, match="already amended"):
        ledger.amend_development_clock(by="user", note="again")
    other = _ledger(tmp_path / "other")
    for by, note in (("", "note"), ("user", " ")):
        with pytest.raises(ValueError, match="who gave it"):
            other.amend_development_clock(by=by, note=note)
    assert other.development_clock_amended is False


def test_after_an_amendment_no_development_session_starts_before_the_interfaces_are_declared_ready(tmp_path):
    ledger, _ = _amended(tmp_path)
    count = len(ledger.entries)
    with pytest.raises(LedgerRefusal) as refused:
        _session(ledger, phase="development", role="actor")
    assert refused.value.reasons == ("development_interfaces_not_declared_ready",)
    assert len(ledger.entries) == count and ledger.development_window_started_at is None


def test_the_readiness_entry_needs_an_amendment_and_names_what_is_ready(tmp_path):
    plain = _ledger(tmp_path / "plain")
    with pytest.raises(ValueError, match="amend"):
        _ready(plain)
    ledger, _ = _amended(tmp_path)
    with pytest.raises(ValueError, match="names"):
        ledger.declare_interfaces_ready(by="Agent A", note="n", interfaces=(), framework_version="0.4.0")
    _ready(ledger)
    entry = ledger.entries[-1]
    assert entry["entry"] == "development_interfaces_ready" and entry["interfaces"] == ["trajectory export", "camera inputs"]
    assert entry["framework_version"] == "0.4.0" and ledger.development_interfaces_ready is True
    with pytest.raises(ValueError, match="already"):
        _ready(ledger)


def test_the_window_starts_at_the_first_development_actor_session_after_the_amendment(tmp_path):
    ledger, original = _amended(tmp_path)
    _ready(ledger)
    assert ledger.development_window_started_at is None
    _session(ledger, phase="development", role="actor")
    kinds = [entry["entry"] for entry in ledger.entries]
    assert kinds.count("development_window_start") == 1
    assert kinds.index("development_window_start") < len(kinds) - 2  # before the session's own two entries
    start = next(entry for entry in ledger.entries if entry["entry"] == "development_window_start")
    assert ledger.development_window_started_at == start["time"] > original
    assert ledger.development_window_ends_at == start["time"] + 8 * 3600
    assert ledger.development_clock_started_at == original  # the original event is still told as it was
    _session(ledger, phase="development", role="coordinator")
    assert [entry["entry"] for entry in ledger.entries].count("development_window_start") == 1
    again = _ledger(tmp_path)
    assert again.development_window_started_at == start["time"] and again.development_clock_started_at == original


def test_before_the_window_a_development_session_of_another_role_is_refused(tmp_path):
    ledger, _ = _amended(tmp_path)
    _ready(ledger)
    with pytest.raises(LedgerRefusal) as refused:
        _session(ledger, phase="development", role="coordinator")
    assert refused.value.reasons == ("development_window_opens_with_an_actor_session",)
    assert ledger.development_window_started_at is None


def test_a_rehearsal_session_and_a_refused_session_do_not_start_the_window(tmp_path):
    ledger, _ = _amended(tmp_path)
    _ready(ledger)
    _session(ledger, phase="rehearsal")
    with pytest.raises(LedgerRefusal):
        _session(ledger, phase="development", role="actor", estimate=10**9)
    assert ledger.development_window_started_at is None


def test_when_the_window_is_over_no_development_session_and_no_development_reset_starts(tmp_path):
    ledger, _ = _amended(tmp_path)
    _ready(ledger)
    _session(ledger, phase="development", role="actor")
    ledger.start_development_reset("plan drawer-revision-0002")  # inside the window: allowed
    ledger._clock.now += 8 * 3600
    with pytest.raises(LedgerRefusal) as refused:
        _session(ledger, phase="development", role="actor")
    assert refused.value.reasons == ("development_window_over",)
    with pytest.raises(LedgerRefusal) as refused:
        ledger.start_development_reset("plan drawer-revision-0003")
    assert refused.value.reasons == ("development_window_over",)
    _session(ledger, phase="report", role="final_report")  # the report has its own phase


def test_after_an_amendment_a_development_reset_waits_for_the_window(tmp_path):
    ledger, _ = _amended(tmp_path)
    with pytest.raises(LedgerRefusal) as refused:
        ledger.start_development_reset("plan drawer-revision-0002")
    assert refused.value.reasons == ("development_window_not_started",)
    _ready(ledger)
    _session(ledger, phase="development", role="actor")
    started = ledger.start_development_reset("plan drawer-revision-0002")
    assert started == ledger.development_window_started_at
    assert ledger.entries[-1]["entry"] == "development_reset" and "0002" in ledger.entries[-1]["reason"]


def test_without_an_amendment_the_window_is_the_original_clock_and_its_eight_hours_bind(tmp_path):
    ledger = _ledger(tmp_path)
    started = ledger.start_development_reset("first development reset")
    assert started == ledger.development_clock_started_at == ledger.development_window_started_at
    assert ledger.development_window_ends_at == started + 8 * 3600
    _session(ledger, phase="development", role="coordinator")  # no amendment: any role, as before
    ledger._clock.now += 8 * 3600
    with pytest.raises(LedgerRefusal) as refused:
        _session(ledger, phase="development", role="actor")
    assert refused.value.reasons == ("development_window_over",)


def test_the_summary_tells_the_original_start_the_amendment_and_the_window(tmp_path):
    ledger, original = _amended(tmp_path)
    told = ledger.summary()
    assert told["development_clock_started_at"] == original and told["development_clock_amended"] is True
    assert told["development_window_started_at"] is None and told["development_interfaces_ready"] is False
    _ready(ledger)
    _session(ledger, phase="development", role="actor")
    told = ledger.summary()
    assert told["development_window_started_at"] == ledger.development_window_started_at
    assert told["development_window_ends_at"] == ledger.development_window_ends_at


# ------------------------------------------------------- the working plan and the diagnostic reserve
# The user's decision of 2026-11-26 (PROJECT.md D73, decision 4) with the numbers of the answer of 2026-11-27 (D74): the
# authorization is 32,000,000, formal work is planned against 30,000,000 (Curator returns, Proposer trials the Curator asks
# for and second passes under the registered rules are formal), and the 2,000,000 between them is only for preregistered conditional diagnostics, each
# with its trigger, its question and its allowance, and with the trigger that fired recorded before the first draw.
def _start(ledger, estimate, **options) -> str:
    return ledger.start_session(
        role="actor", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=estimate, claude_code_version="2.1.323", **options
    )


def _charge(ledger, tokens, **options) -> None:
    session = _start(ledger, tokens, **options)
    ledger.end_session(session, status="ok", usage=_usage(inp=tokens, created=0, out=0, read=0), reconciled=True, raw={})


def _registered(ledger, name="ablation", allowance=800_000, fired=True) -> None:
    ledger.register_diagnostic(
        name, trigger="a change of the final library qualifies", question="what that change contributes downstream",
        allowance_tokens=allowance, by="operator", note="registered before the learning cycles",
    )
    if fired:
        ledger.record_diagnostic_trigger(name, evidence="the host's record of the locked target", by="operator")


def test_a_new_ledger_holds_the_plan_and_the_reserve_apart(tmp_path):
    ledger = _ledger(tmp_path)

    assert (ledger.formal_spent_tokens, ledger.diagnostic_spent_tokens) == (0, 0)
    assert (ledger.formal_remaining_tokens, ledger.reserve_remaining_tokens) == (39_350_000, 2_000_000)
    assert ledger.formal_remaining_tokens + ledger.reserve_remaining_tokens == ledger.remaining_tokens == ALLOWANCE


def test_a_formal_session_is_not_estimated_beyond_the_working_plan(tmp_path):
    ledger = _ledger(tmp_path)
    _charge(ledger, 38_850_000)

    with pytest.raises(LedgerRefusal) as refusal:
        _start(ledger, 600_000)

    assert refusal.value.reasons == ("estimate_beyond_the_formal_plan",)
    assert ledger.remaining_tokens == 2_500_000  # the authorization alone would have held it: the reserve is not for formal work
    _charge(ledger, 500_000)  # what the plan still holds can be estimated
    assert (ledger.formal_remaining_tokens, ledger.reserve_remaining_tokens) == (0, 2_000_000)


def test_the_reserve_is_drawn_only_by_a_registered_diagnostic_whose_trigger_was_recorded(tmp_path):
    ledger = _ledger(tmp_path)

    with pytest.raises(LedgerRefusal) as unknown:
        _start(ledger, 300_000, diagnostic="ablation")
    _registered(ledger, fired=False)
    with pytest.raises(LedgerRefusal) as not_fired:
        _start(ledger, 300_000, diagnostic="ablation")
    ledger.record_diagnostic_trigger("ablation", evidence="the host's record of the locked target", by="operator")
    _charge(ledger, 250_000, diagnostic="ablation")

    assert unknown.value.reasons == ("diagnostic_not_registered:ablation",)
    assert not_fired.value.reasons == ("diagnostic_trigger_not_recorded:ablation",)
    assert (ledger.spent_tokens, ledger.diagnostic_spent_tokens, ledger.formal_spent_tokens) == (250_000, 250_000, 0)
    assert (ledger.formal_remaining_tokens, ledger.reserve_remaining_tokens) == (39_350_000, 1_750_000)
    started = [entry for entry in ledger.entries if entry["entry"] == "session_start"]
    assert started[-1]["diagnostic"] == "ablation"
    kinds = [entry["entry"] for entry in ledger.entries]
    assert kinds.index("diagnostic_registered") < kinds.index("diagnostic_trigger") < kinds.index("session_start")


def test_a_formal_session_names_no_diagnostic_and_is_charged_to_the_plan(tmp_path):
    ledger = _ledger(tmp_path)
    _registered(ledger)

    _charge(ledger, 400_000)  # a formal session, a repeat among them: never charged to the reserve

    started = [entry for entry in ledger.entries if entry["entry"] == "session_start"]
    assert "diagnostic" not in started[-1]
    assert (ledger.formal_spent_tokens, ledger.diagnostic_spent_tokens, ledger.reserve_remaining_tokens) == (400_000, 0, 2_000_000)


def test_a_diagnostic_stays_within_its_allowance_and_within_what_the_reserve_still_holds(tmp_path):
    ledger = _ledger(tmp_path)
    _registered(ledger, "first", allowance=1_500_000)
    _registered(ledger, "second", allowance=1_500_000)  # conditional: together more than the reserve, which the draws may not exceed

    with pytest.raises(LedgerRefusal) as beyond_its_own:
        _start(ledger, 1_600_000, diagnostic="first")
    _charge(ledger, 1_400_000, diagnostic="first")
    with pytest.raises(LedgerRefusal) as beyond_the_reserve:
        _start(ledger, 700_000, diagnostic="second")
    with pytest.raises(LedgerRefusal) as used:
        _start(ledger, 200_000, diagnostic="first")
    _charge(ledger, 600_000, diagnostic="second")

    assert beyond_its_own.value.reasons == ("estimate_beyond_the_allowance_of_the_diagnostic:first",)
    assert beyond_the_reserve.value.reasons == ("estimate_beyond_the_diagnostic_reserve",)
    assert used.value.reasons == ("estimate_beyond_the_allowance_of_the_diagnostic:first",)
    assert ledger.diagnostics == {
        "first": {"allowance_tokens": 1_500_000, "spent_tokens": 1_400_000, "trigger_recorded": True},
        "second": {"allowance_tokens": 1_500_000, "spent_tokens": 600_000, "trigger_recorded": True},
    }
    assert (ledger.reserve_remaining_tokens, ledger.formal_remaining_tokens) == (0, 39_350_000)


def test_a_diagnostic_is_registered_once_with_its_trigger_its_question_and_its_allowance(tmp_path):
    ledger = _ledger(tmp_path)
    _registered(ledger, fired=False)
    entry = [entry for entry in ledger.entries if entry["entry"] == "diagnostic_registered"][0]

    assert (entry["diagnostic"], entry["allowance_tokens"]) == ("ablation", 800_000)
    assert entry["trigger"] and entry["question"] and entry["by"] == "operator" and entry["note"]
    with pytest.raises(ValueError, match="already registered"):
        _registered(ledger, fired=False)
    for bad in (0, -1, 1.5, "800000", True, 2_000_001):  # not a count, or more than the whole reserve
        with pytest.raises(ValueError, match="allowance"):
            ledger.register_diagnostic("other", trigger="t", question="q", allowance_tokens=bad, by="operator", note="n")
    for field in ("trigger", "question", "by", "note"):
        texts = {"trigger": "t", "question": "q", "by": "operator", "note": "n", field: " "}
        with pytest.raises(ValueError, match="trigger, its question"):
            ledger.register_diagnostic("other", allowance_tokens=1, **texts)
    with pytest.raises(ValueError, match="not a registered diagnostic"):
        ledger.record_diagnostic_trigger("other", evidence="e", by="operator")
    with pytest.raises(ValueError, match="evidence"):
        ledger.record_diagnostic_trigger("ablation", evidence="", by="operator")


def test_what_a_session_may_still_be_charged_is_the_plan_for_formal_work_and_its_allowance_for_a_diagnostic(tmp_path):
    ledger = _ledger(tmp_path)
    _registered(ledger, "small", allowance=300_000)
    _registered(ledger, "large", allowance=1_900_000)

    assert (ledger.room_tokens(), ledger.room_tokens("small"), ledger.room_tokens("large")) == (39_350_000, 300_000, 1_900_000)
    _charge(ledger, 38_350_000)
    _charge(ledger, 200_000, diagnostic="small")
    assert (ledger.room_tokens(), ledger.room_tokens("small"), ledger.room_tokens("large")) == (1_000_000, 100_000, 1_800_000)
    assert ledger.room_tokens("unknown") == 0
    # A formal session that used more than the plan held: the authorization bounds what the reserve can still give.
    ledger.end_session(_start(ledger, 1_000_000), status="ok", usage=_usage(inp=1_900_001, created=0, out=0, read=0), reconciled=True, raw={})
    assert ledger.remaining_tokens == 899_999 and ledger.formal_remaining_tokens == -900_001
    assert (ledger.room_tokens(), ledger.room_tokens("large")) == (-900_001, 899_999)


def test_the_summary_reports_the_plan_and_the_reserve(tmp_path):
    ledger = _ledger(tmp_path)
    _registered(ledger)
    _charge(ledger, 1_000_000)
    _charge(ledger, 300_000, diagnostic="ablation")

    summary = ledger.summary()

    assert (summary["formal_spent_tokens"], summary["formal_remaining_tokens"]) == (1_000_000, 38_350_000)
    assert (summary["diagnostic_spent_tokens"], summary["reserve_remaining_tokens"]) == (300_000, 1_700_000)
    assert summary["diagnostics"] == {"ablation": {"allowance_tokens": 800_000, "spent_tokens": 300_000, "trigger_recorded": True}}
