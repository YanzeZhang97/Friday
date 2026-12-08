"""The amendments of 2026-11-14 in the shared ledger: a raised allowance, a new development round, the stages after it.

The user's instruction of 2026-11-14, item 4: the cumulative shared limit goes
from 2,000,000 to 3,000,000 with every earlier charge retained; a new
four-hour development window starts at the earlier of the first actor session
or development reset of the new round, after a readiness checkpoint; up to
three development episodes; the frozen checks keep 120 minutes and the final
report 60. Nothing earlier is rewritten, refunded or reset.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from friday_agent.campaign import load_campaign
from friday_agent.ledger import LedgerRefusal, UsageLedger

CAMPAIGN = load_campaign(Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
MODEL = "claude-opus-5-5"
HOUR = 3600.0


class Clock:
    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        self.now += 1.0
        return self.now


def _usage(charged: int) -> dict:
    return {"input_tokens": charged, "cache_creation_input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 7}


def _session(ledger, *, phase="development", role="actor", estimate=50_000, charged=150):
    session = ledger.start_session(role=role, phase=phase, model=MODEL, effort="xhigh", estimate_tokens=estimate, claude_code_version="2.1.325")
    return ledger.end_session(session, status="ok", usage=_usage(charged), reconciled=True, raw={})


def _earlier_ledger(tmp_path) -> Path:
    """A ledger as the cycle left it: opened under 2,000,000, the first window used and over, 1,862,842 charged."""
    path = tmp_path / "host_only" / "ledger.jsonl"
    path.parent.mkdir(parents=True)
    lines = [
        {"entry": "open", "schema": 1, "campaign": "w0-first-drawer", "allowance_tokens": 2_000_000, "counting": "cache_reads_excluded", "rehearsals_approved": 2, "time": 10.0},
        {"entry": "development_clock_start", "reason": "first development reset", "time": 20.0},
        {"entry": "development_clock_amendment", "by": "user", "note": "n", "original_start": 20.0, "window_starts_at": "first_development_actor_session_after_interfaces_ready", "kept": [], "time": 30.0},
        {"entry": "development_interfaces_ready", "by": "Agent A", "note": "n", "interfaces": ["x"], "framework_version": "0.4.0", "time": 40.0},
        {"entry": "development_window_start", "reason": "first development actor session after the amendment", "role": "actor", "time": 50.0},
        {"entry": "session_start", "session": "s1", "role": "actor", "phase": "development", "model_requested": MODEL, "effort_requested": "xhigh", "estimate_tokens": 1_900_000, "claude_code_version": "2.1.325", "time": 51.0},
        {"entry": "session_end", "session": "s1", "status": "ok", "usage": _usage(1_862_842), "budget_tokens": 1_862_842, "full_usage_tokens": 1_862_849, "reconciled": True, "overrun_tokens": 0, "raw": {}, "time": 60.0},
        {"entry": "development_reset", "reason": "plan drawer-dev-0004", "time": 70.0},
    ]
    path.write_text("".join(json.dumps(line, sort_keys=True) + "\n" for line in lines))
    return path


def _opened(tmp_path, now: float = 50.0 + 9 * HOUR) -> tuple[UsageLedger, Path]:
    path = _earlier_ledger(tmp_path)
    return UsageLedger.open(path, campaign=CAMPAIGN, clock=Clock(now)), path


def _raised(ledger) -> None:
    """The amendments of 2026-11-14, 2026-11-15 and 2026-11-19, each as an entry of its own, in the order the user gave them."""
    ledger.amend_allowance(3_000_000, by="user", note="the user's instruction of 2026-11-14, about 00:55, item 4")
    ledger.amend_allowance(4_500_000, by="user", note="the user's instruction of 2026-11-14, about 17:30, item 1")
    ledger.amend_allowance(5_000_000, by="user", note="the user's instruction of 2026-11-15, about 02:35, item 2")
    ledger.amend_allowance(6_000_000, by="user", note="the user's follow-up instruction of 2026-11-15, 09:49, item 8")
    ledger.amend_allowance(10_000_000, by="user", note="the user's instruction of 2026-11-15, about 19:28, item 1")
    ledger.amend_allowance(15_000_000, by="user", note="the user's instruction of 2026-11-19, about 23:50, the second decision")
    ledger.amend_allowance(17_000_000, by="user", note="the user's instruction of 2026-11-25, about 12:50, item 5")
    ledger.amend_allowance(20_000_000, by="user", note="the user's instruction of 2026-11-25, about 23:28, decision 1")
    ledger.amend_allowance(28_000_000, by="user", note="the user's instruction of 2026-11-26, 23:39, decision 4")
    ledger.amend_allowance(32_000_000, by="user", note="the user's answer of 2026-11-27 on the budget rule")
    ledger.amend_allowance(33_000_000, by="user", note="the user's instruction of 2026-11-29: the approved cumulative ceiling")
    ledger.amend_allowance(35_000_000, by="user", note="the user's decision of 2026-11-30, 22:12, decision 1")
    ledger.amend_allowance(36_750_000, by="user", note="the user's instruction of 2026-12-02, 13:42: the ceiling of the continuation")
    ledger.amend_allowance(41_350_000, by="user", note="the user's decision of 2026-12-03, 11:23, decision 4")


def _round(ledger) -> None:
    _raised(ledger)
    ledger.authorize_development_round(2, by="user", note="the user's instruction of 2026-11-14, item 4")


def _ready(ledger) -> dict:
    return ledger.declare_round_ready(
        by="Agent A", note="CPU corrections ready", checkpoint=("geometry contract", "drop evaluation"), framework_version="0.6.0"
    )


# ------------------------------------------------------------------------------ the allowance
def test_a_new_ledger_opens_with_the_allowance_the_campaign_now_has(tmp_path):
    ledger = UsageLedger.open(tmp_path / "ledger.jsonl", campaign=CAMPAIGN, clock=Clock())

    assert ledger.allowance_tokens == 41_350_000 and ledger.blocked == ()


def test_the_ledger_of_the_cycle_keeps_its_first_line_and_waits_for_the_amendment_to_be_entered(tmp_path):
    ledger, path = _opened(tmp_path)
    first_line = path.read_text().splitlines()[0]

    # The configuration says 15,000,000 and the ledger still says 2,000,000: nothing is charged until they agree.
    assert ledger.allowance_tokens == 2_000_000 and ledger.blocked == ("allowance_differs_from_the_campaign",)
    with pytest.raises(LedgerRefusal):
        _session(ledger, phase="report", role="final_report")

    entry = ledger.amend_allowance(3_000_000, by="user", note="the user's instruction of 2026-11-14, item 4")

    assert entry["entry"] == "allowance_amendment" and (entry["from_tokens"], entry["to_tokens"]) == (2_000_000, 3_000_000)
    assert entry["charged_before"] == 1_862_842 and entry["by"] == "user"
    assert ledger.allowance_tokens == 3_000_000 and ledger.spent_tokens == 1_862_842 and ledger.remaining_tokens == 1_137_158
    # The first amendment is entered and the second is not: the ledger still differs from the configuration.
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)

    second = ledger.amend_allowance(4_500_000, by="user", note="the user's instruction of 2026-11-14, about 17:30, item 1")

    assert (second["from_tokens"], second["to_tokens"], second["charged_before"]) == (3_000_000, 4_500_000, 1_862_842)
    assert ledger.allowance_tokens == 4_500_000 and ledger.spent_tokens == 1_862_842 and ledger.remaining_tokens == 2_637_158
    # The amendment of 2026-11-15 is not entered yet: the ledger still differs from the configuration.
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)

    third = ledger.amend_allowance(5_000_000, by="user", note="the user's instruction of 2026-11-15, about 02:35, item 2")

    assert (third["from_tokens"], third["to_tokens"], third["charged_before"]) == (4_500_000, 5_000_000, 1_862_842)
    assert ledger.allowance_tokens == 5_000_000 and ledger.spent_tokens == 1_862_842 and ledger.remaining_tokens == 3_137_158
    # The follow-up amendment of 2026-11-15 is not entered yet: the ledger still differs from the configuration.
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)

    fourth = ledger.amend_allowance(6_000_000, by="user", note="the user's follow-up instruction of 2026-11-15, 09:49, item 8")

    assert (fourth["from_tokens"], fourth["to_tokens"], fourth["charged_before"]) == (5_000_000, 6_000_000, 1_862_842)
    assert ledger.allowance_tokens == 6_000_000 and ledger.spent_tokens == 1_862_842 and ledger.remaining_tokens == 4_137_158
    # The evening amendment of 2026-11-15 is not entered yet: the ledger still differs from the configuration.
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)

    fifth = ledger.amend_allowance(10_000_000, by="user", note="the user's instruction of 2026-11-15, about 19:28, item 1")

    # 4,000,000 are added and nothing is reset: what was charged before is charged still.
    assert (fifth["from_tokens"], fifth["to_tokens"], fifth["charged_before"]) == (6_000_000, 10_000_000, 1_862_842)
    assert ledger.allowance_tokens == 10_000_000 and ledger.spent_tokens == 1_862_842 and ledger.remaining_tokens == 8_137_158
    # The amendment of 2026-11-19 is not entered yet: the ledger still differs from the configuration.
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)

    sixth = ledger.amend_allowance(15_000_000, by="user", note="the user's instruction of 2026-11-19, about 23:50, the second decision")

    # 5,000,000 are added and nothing is reset or refunded: what was charged before is charged still.
    assert (sixth["from_tokens"], sixth["to_tokens"], sixth["charged_before"]) == (10_000_000, 15_000_000, 1_862_842)
    assert sixth["kept"] == ["first_line", "token_charges", "sessions", "episode_history"]
    assert ledger.allowance_tokens == 15_000_000 and ledger.spent_tokens == 1_862_842 and ledger.remaining_tokens == 13_137_158
    # The amendment of 2026-11-25 (PROJECT.md D69) is not entered yet.
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    seventh = ledger.amend_allowance(17_000_000, by="user", note="the user's instruction of 2026-11-25, about 12:50, item 5")
    assert (seventh["from_tokens"], seventh["to_tokens"], seventh["charged_before"]) == (15_000_000, 17_000_000, 1_862_842)
    # The second amendment of 2026-11-25 (PROJECT.md D71) is not entered yet.
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    eighth = ledger.amend_allowance(20_000_000, by="user", note="the user's instruction of 2026-11-25, about 23:28, decision 1")
    assert (eighth["from_tokens"], eighth["to_tokens"], eighth["charged_before"]) == (17_000_000, 20_000_000, 1_862_842)
    # The amendment of 2026-11-26 (PROJECT.md D73) is not entered yet.
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    ninth = ledger.amend_allowance(28_000_000, by="user", note="the user's decision of 2026-11-26, 23:39, decision 4")
    assert (ninth["from_tokens"], ninth["to_tokens"], ninth["charged_before"]) == (20_000_000, 28_000_000, 1_862_842)
    # The amendment of 2026-11-27 (PROJECT.md D74) is not entered yet.
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    tenth = ledger.amend_allowance(32_000_000, by="user", note="the user's answer of 2026-11-27 on the budget rule")
    assert (tenth["from_tokens"], tenth["to_tokens"], tenth["charged_before"]) == (28_000_000, 32_000_000, 1_862_842)
    # The amendment of 2026-11-29 (PROJECT.md D82) is not entered yet.
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    eleventh = ledger.amend_allowance(33_000_000, by="user", note="the user's instruction of 2026-11-29: the approved cumulative ceiling")
    assert (eleventh["from_tokens"], eleventh["to_tokens"], eleventh["charged_before"]) == (32_000_000, 33_000_000, 1_862_842)
    # The amendment of 2026-11-30 (PROJECT.md D88) is not entered yet.
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    twelfth = ledger.amend_allowance(35_000_000, by="user", note="the user's decision of 2026-11-30, 22:12, decision 1")
    assert (twelfth["from_tokens"], twelfth["to_tokens"], twelfth["charged_before"]) == (33_000_000, 35_000_000, 1_862_842)
    # The amendment of 2026-12-02 (PROJECT.md D93) is not entered yet.
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    thirteenth = ledger.amend_allowance(36_750_000, by="user", note="the user's instruction of 2026-12-02, 13:42: the ceiling of the continuation")
    assert (thirteenth["from_tokens"], thirteenth["to_tokens"], thirteenth["charged_before"]) == (35_000_000, 36_750_000, 1_862_842)
    # The amendment of 2026-12-03 (PROJECT.md D96) is not entered yet.
    assert ledger.blocked == ("allowance_differs_from_the_campaign",)
    fourteenth = ledger.amend_allowance(41_350_000, by="user", note="the user's decision of 2026-12-03, 11:23, decision 4")
    assert (fourteenth["from_tokens"], fourteenth["to_tokens"], fourteenth["charged_before"]) == (36_750_000, 41_350_000, 1_862_842)
    assert ledger.blocked == () and path.read_text().splitlines()[0] == first_line  # the first line is what it was
    again = UsageLedger.open(path, campaign=CAMPAIGN, clock=Clock())
    assert again.allowance_tokens == 41_350_000 and again.remaining_tokens == 39_487_158
    # Every charge made before the plan counts as formal work; nothing was drawn from the reserve.
    assert (again.formal_spent_tokens, again.formal_remaining_tokens, again.reserve_remaining_tokens) == (1_862_842, 37_487_158, 2_000_000)
    assert [entry["to_tokens"] for entry in again.entries if entry["entry"] == "allowance_amendment"] == [
        3_000_000,
        4_500_000,
        5_000_000,
        6_000_000,
        10_000_000,
        15_000_000,
        17_000_000,
        20_000_000,
        28_000_000,
        32_000_000,
        33_000_000,
        35_000_000,
        36_750_000,
        41_350_000,
    ]


def test_an_amendment_is_a_step_the_campaign_names_from_the_number_the_ledger_holds(tmp_path):
    ledger, _ = _opened(tmp_path)

    # 15,000,000 is the campaign's number, but not in one step from 2,000,000: each amendment is its own entry.
    for tokens in (2_000_000, 1_000_000, 4_000_000, 3_000_000.0, 4_500_000, 5_000_000, 6_000_000, 10_000_000, 15_000_000):
        with pytest.raises(ValueError):
            ledger.amend_allowance(tokens, by="user", note="n")
    for by, note in (("", "n"), ("user", " ")):
        with pytest.raises(ValueError):
            ledger.amend_allowance(3_000_000, by=by, note=note)
    ledger.amend_allowance(3_000_000, by="user", note="n")
    for tokens in (3_000_000, 4_000_000, 5_000_000, 4_500_000.0):
        with pytest.raises(ValueError):
            ledger.amend_allowance(tokens, by="user", note="again")
    ledger.amend_allowance(4_500_000, by="user", note="n")
    for tokens in (4_500_000, 4_800_000, 5_000_000.0, 6_000_000):
        with pytest.raises(ValueError):
            ledger.amend_allowance(tokens, by="user", note="again")
    ledger.amend_allowance(5_000_000, by="user", note="n")
    for tokens in (5_000_000, 5_500_000, 6_000_000.0, 7_000_000):
        with pytest.raises(ValueError):
            ledger.amend_allowance(tokens, by="user", note="again")
    ledger.amend_allowance(6_000_000, by="user", note="n")
    for tokens in (6_000_000, 7_000_000, 9_000_000, 10_000_000.0, 12_000_000):
        with pytest.raises(ValueError):
            ledger.amend_allowance(tokens, by="user", note="again")
    ledger.amend_allowance(10_000_000, by="user", note="n")
    # 12,000,000 was proposed and is not a step the user gave: the step from 10,000,000 is to 15,000,000.
    for tokens in (10_000_000, 12_000_000, 15_000_000.0, 20_000_000):
        with pytest.raises(ValueError):
            ledger.amend_allowance(tokens, by="user", note="again")
    ledger.amend_allowance(15_000_000, by="user", note="n")
    with pytest.raises(ValueError):
        ledger.amend_allowance(15_000_000, by="user", note="again")
    assert ledger.allowance_tokens == 15_000_000
    # The step from 15,000,000 is to 17,000,000 (the instruction of 2026-11-25), and nothing follows it.
    for tokens in (16_000_000, 20_000_000):
        with pytest.raises(ValueError):
            ledger.amend_allowance(tokens, by="user", note="again")
    ledger.amend_allowance(17_000_000, by="user", note="n")
    with pytest.raises(ValueError):
        ledger.amend_allowance(18_000_000, by="user", note="again")
    assert ledger.allowance_tokens == 17_000_000


def test_a_ledger_without_listed_steps_takes_one_step_to_the_campaigns_number(tmp_path):
    """A ledger that is built without the campaign's list (as older callers did) keeps the earlier rule."""
    path = _earlier_ledger(tmp_path)
    entries = [json.loads(line) for line in path.read_text().splitlines()]
    ledger = UsageLedger(path, entries, Clock(), 2, 8 * HOUR, allowance_of_campaign=3_000_000)

    with pytest.raises(ValueError):
        ledger.amend_allowance(4_500_000, by="user", note="n")
    ledger.amend_allowance(3_000_000, by="user", note="n")
    assert ledger.allowance_tokens == 3_000_000 and ledger.blocked == ()


def test_a_ledger_of_an_allowance_the_campaign_never_had_is_refused(tmp_path):
    path = _earlier_ledger(tmp_path)
    lines = path.read_text().splitlines()
    head = json.loads(lines[0]) | {"allowance_tokens": 1_500_000}
    path.write_text("\n".join([json.dumps(head, sort_keys=True), *lines[1:]]) + "\n")

    with pytest.raises(ValueError, match="not the ledger of this campaign"):
        UsageLedger.open(path, campaign=CAMPAIGN, clock=Clock())


# ---------------------------------------------------------------------------------- the round
def test_before_a_round_is_authorized_the_closed_window_still_refuses(tmp_path):
    ledger, _ = _opened(tmp_path)
    _raised(ledger)

    with pytest.raises(LedgerRefusal) as refused:
        _session(ledger)
    assert refused.value.reasons == ("development_window_over",)
    assert ledger.development_reset_refusal() == ("development_window_over",)


def test_a_round_is_authorized_on_the_campaigns_terms_and_waits_for_its_readiness_checkpoint(tmp_path):
    ledger, _ = _opened(tmp_path)
    before = list(ledger.entries)
    _round(ledger)

    entry = ledger.entries[-1]
    assert entry["entry"] == "development_round" and entry["round"] == 2 and entry["hours"] == 4 and entry["episodes"] == 3
    assert entry["starts_at"] == "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint"
    assert list(ledger.entries[: len(before)]) == before  # nothing earlier is touched
    assert ledger.development_window_started_at == 50.0 and ledger.development_clock_started_at == 20.0  # the earlier clock as it was
    with pytest.raises(LedgerRefusal) as refused:
        _session(ledger)
    assert refused.value.reasons == ("development_round_not_declared_ready",)
    assert ledger.development_reset_refusal() == ("development_round_not_declared_ready",)
    assert ledger.development_round_started_at is None


def test_the_readiness_checkpoint_is_an_entry_with_what_is_ready_and_does_not_start_the_window(tmp_path):
    ledger, _ = _opened(tmp_path)
    _round(ledger)

    entry = _ready(ledger)

    assert entry["entry"] == "development_round_ready" and entry["round"] == 2
    assert entry["checkpoint"] == ["geometry contract", "drop evaluation"] and entry["framework_version"] == "0.6.0"
    assert ledger.development_round_ready is True and ledger.development_round_started_at is None  # preparation is not the window
    with pytest.raises(ValueError):
        _ready(ledger)
    with pytest.raises(ValueError):
        ledger.declare_round_ready(by="Agent A", note="n", checkpoint=(), framework_version="0.6.0")


def test_the_first_actor_session_of_the_round_starts_its_window_with_absolute_times(tmp_path):
    ledger, path = _opened(tmp_path)
    _round(ledger)
    _ready(ledger)
    ledger._clock.now += 1234.0  # waiting before the start is not in the window

    _session(ledger)

    start = next(entry for entry in ledger.entries if entry["entry"] == "development_round_start")
    assert start["round"] == 2 and start["reason"] == "first actor session of the round"
    assert start["ends_at"] == start["starts_at"] + 4 * HOUR and start["starts_at"] == start["time"]
    assert (ledger.development_round_started_at, ledger.development_round_ends_at) == (start["starts_at"], start["ends_at"])
    kinds = [entry["entry"] for entry in ledger.entries]
    assert kinds.index("development_round_start") < kinds.index("session_start", kinds.index("development_round"))
    _session(ledger, role="coordinator")  # inside the window another role may work
    assert kinds.count("development_round_start") == 1
    told = UsageLedger.open(path, campaign=CAMPAIGN, clock=Clock()).summary()
    assert told["development_round"] == 2 and told["development_round_started_at"] == start["starts_at"]
    assert told["development_round_ends_at"] == start["ends_at"] and told["development_window_started_at"] == 50.0


def test_a_development_reset_starts_the_window_when_it_comes_first(tmp_path):
    ledger, _ = _opened(tmp_path)
    _round(ledger)
    _ready(ledger)

    started = ledger.start_development_reset("plan drawer-dev-0005")

    start = next(entry for entry in ledger.entries if entry["entry"] == "development_round_start")
    assert start["reason"] == "first development reset of the round" and started == start["starts_at"]
    assert ledger.entries[-1]["entry"] == "development_reset" and ledger.entries[-1]["round"] == 2


def test_another_role_does_not_open_the_round(tmp_path):
    ledger, _ = _opened(tmp_path)
    _round(ledger)
    _ready(ledger)

    with pytest.raises(LedgerRefusal) as refused:
        _session(ledger, role="verifier")
    assert refused.value.reasons == ("development_round_opens_with_an_actor_session_or_a_reset",)
    assert ledger.development_round_started_at is None


def test_once_started_waiting_counts_and_after_four_hours_nothing_of_development_starts(tmp_path):
    ledger, _ = _opened(tmp_path)
    _round(ledger)
    _ready(ledger)
    _session(ledger)
    ledger._clock.now += 4 * HOUR - 100.0
    ledger.start_development_reset("plan drawer-dev-0005")  # still inside
    ledger._clock.now += 200.0

    with pytest.raises(LedgerRefusal) as refused:
        _session(ledger)
    assert refused.value.reasons == ("development_round_over",)
    with pytest.raises(LedgerRefusal) as refused:
        ledger.start_development_reset("plan drawer-dev-0006")
    assert refused.value.reasons == ("development_round_over",) == ledger.development_reset_refusal()


def test_a_round_allows_its_number_of_development_episodes_and_no_more(tmp_path):
    ledger, _ = _opened(tmp_path)
    _round(ledger)
    _ready(ledger)

    for name in ("0005", "0006", "0007"):
        ledger.start_development_reset(f"plan drawer-dev-{name}")
    assert ledger.development_round_resets == 3
    with pytest.raises(LedgerRefusal) as refused:
        ledger.start_development_reset("plan drawer-dev-0008")
    assert refused.value.reasons == ("development_round_episodes_used_up",) == ledger.development_reset_refusal()
    # The resets of the earlier window are history: they are neither counted in the round nor removed.
    assert [entry["reason"] for entry in ledger.entries if entry["entry"] == "development_reset"][0] == "plan drawer-dev-0004"


def test_a_round_is_the_campaigns_next_round_and_is_authorized_once(tmp_path):
    ledger, _ = _opened(tmp_path)
    _raised(ledger)

    with pytest.raises(ValueError):
        ledger.authorize_development_round(4, by="user", note="n")  # not a round of the campaign
    with pytest.raises(ValueError):
        ledger.authorize_development_round(3, by="user", note="n")  # a round of the campaign, but not the next one
    with pytest.raises(ValueError):
        ledger.authorize_development_round(2, by="", note="n")
    with pytest.raises(ValueError):
        ledger.declare_round_ready(by="Agent A", note="n", checkpoint=("x",), framework_version="0.6.0")  # no round yet
    ledger.authorize_development_round(2, by="user", note="n")
    with pytest.raises(ValueError):
        ledger.authorize_development_round(2, by="user", note="again")


def test_the_seventh_round_comes_after_the_sixth_and_the_twenty_fourth_is_the_last_the_campaign_names(tmp_path):
    """The user's instruction of 2026-11-15, about 19:28 CST, items 4 and 8: one more round on the same terms; items 7
    and 8: an eighth for the reuse step, registered with one episode more. The instruction of 2026-11-16, about 11:52
    CST, items 2 to 8: a ninth, for the revision of the shared skill package, with fourteen episodes for two tasks.
    The instruction of 2026-11-16, about 19:25 CST, items 2 to 7: a tenth, for the response to a change after the
    shared skill's last check, with fourteen episodes again. The instruction of 2026-11-17, 01:28 CST, items 2 to 7: an
    eleventh, for the validity of a grasp at the point of action, with sixteen episodes. The instruction of 2026-11-18,
    00:16 CST, items 2 to 8: a twelfth, for the shared skill's own check before the close, with twenty episodes. The
    instruction of 2026-11-19, about 04:00 CST, items 2 to 8: a thirteenth, for placement candidates from the scene
    and experience to order them, with twelve episodes. The instruction of 2026-11-19, about 23:50 CST: a fourteenth,
    for the validation of motions, with thirty-six episodes in twelve hours (the readiness tests come before its
    first session)."""
    ledger, _ = _opened(tmp_path)
    _raised(ledger)
    for number in (2, 3, 4, 5):
        ledger.authorize_development_round(number, by="user", note="n")
    with pytest.raises(ValueError, match="the next one"):
        ledger.authorize_development_round(7, by="user", note="n")  # the sixth comes first
    ledger.authorize_development_round(6, by="user", note="n")

    entry = ledger.authorize_development_round(7, by="user", note="the user's instruction of 2026-11-15, about 19:28, items 4 and 8")

    assert entry["round"] == 7 and ledger.development_round == 7 and ledger.development_round_ready is False

    eighth = ledger.authorize_development_round(8, by="user", note="the user's instruction of 2026-11-15, about 19:28, items 7 and 8")

    assert eighth["round"] == 8 and eighth["episodes"] == 4 and ledger.development_round == 8

    ninth = ledger.authorize_development_round(9, by="user", note="the user's instruction of 2026-11-16, about 11:52, items 2 to 8")

    assert ninth["round"] == 9 and ninth["episodes"] == 14 and ledger.development_round == 9

    tenth = ledger.authorize_development_round(10, by="user", note="the user's instruction of 2026-11-16, about 19:25, items 2 to 7")

    assert tenth["round"] == 10 and tenth["episodes"] == 14 and ledger.development_round == 10 and ledger.development_round_ready is False

    eleventh = ledger.authorize_development_round(11, by="user", note="the user's instruction of 2026-11-17, 01:28, items 2 to 7")

    assert eleventh["round"] == 11 and eleventh["episodes"] == 16 and ledger.development_round == 11 and ledger.development_round_ready is False

    twelfth = ledger.authorize_development_round(12, by="user", note="the user's instruction of 2026-11-18, 00:16, items 2 to 8")

    assert twelfth["round"] == 12 and twelfth["episodes"] == 20 and ledger.development_round == 12 and ledger.development_round_ready is False

    thirteenth = ledger.authorize_development_round(13, by="user", note="the user's instruction of 2026-11-19, about 04:00, items 2 to 8")

    assert thirteenth["round"] == 13 and thirteenth["episodes"] == 12 and ledger.development_round == 13 and ledger.development_round_ready is False

    fourteenth = ledger.authorize_development_round(14, by="user", note="the user's instruction of 2026-11-19, about 23:50")

    assert fourteenth["round"] == 14 and fourteenth["episodes"] == 36 and fourteenth["hours"] == 12
    assert ledger.development_round == 14 and ledger.development_round_ready is False

    # The instruction of 2026-11-20, about 15:40 CST: a fifteenth, for the execution-state-planning loop, with twenty-four
    # episodes in eight hours.
    fifteenth = ledger.authorize_development_round(15, by="user", note="the user's instruction of 2026-11-20, about 15:40")

    assert fifteenth["round"] == 15 and fifteenth["episodes"] == 24 and fifteenth["hours"] == 8
    assert ledger.development_round == 15 and ledger.development_round_ready is False

    # The instruction of 2026-11-21, 20:23 CST (PROJECT.md D62): a sixteenth, for continuing from the state the robot
    # actually reaches, with twenty-four episodes in eight hours.
    sixteenth = ledger.authorize_development_round(16, by="user", note="the user's instruction of 2026-11-21, 20:23")

    assert sixteenth["round"] == 16 and sixteenth["episodes"] == 24 and sixteenth["hours"] == 8
    assert ledger.development_round == 16 and ledger.development_round_ready is False

    # The instruction of 2026-11-22 to Agent B (PROJECT.md D63): round 16B, for the hand-off with the bottle held, is
    # the clock's seventeenth round, with twenty-six episodes in eight hours.
    seventeenth = ledger.authorize_development_round(17, by="user", note="the user's instruction of 2026-11-22 to Agent B (round 16B)")

    assert seventeenth["round"] == 17 and seventeenth["episodes"] == 26 and seventeenth["hours"] == 8
    assert ledger.development_round == 17 and ledger.development_round_ready is False

    # The instruction of 2026-11-22 to Agent B after the review of round 16 (PROJECT.md D64): the round on planning after
    # a hand-off, which the user's count calls round 17, is the clock's eighteenth, with twenty-six episodes in eight
    # hours.
    eighteenth = ledger.authorize_development_round(18, by="user", note="the user's instruction of 2026-11-22 to Agent B after the review of round 16")

    assert eighteenth["round"] == 18 and eighteenth["episodes"] == 26 and eighteenth["hours"] == 8
    assert ledger.development_round == 18 and ledger.development_round_ready is False

    # The instruction of 2026-11-23 to Agent B after the review of round 17 (PROJECT.md D65): the round on the planner
    # continuing when a skill ends early, which the user's count calls round 18, is the clock's nineteenth, with
    # twenty-six episodes in eight hours.
    nineteenth = ledger.authorize_development_round(19, by="user", note="the user's instruction of 2026-11-23 to Agent B after the review of round 17")

    assert nineteenth["round"] == 19 and nineteenth["episodes"] == 26 and nineteenth["hours"] == 8
    assert ledger.development_round == 19 and ledger.development_round_ready is False
    # The instruction of 2026-11-24 to Agent B after the review of round 18 (PROJECT.md D66): the comparison of four
    # cases before a round 19 is chosen is the clock's twentieth, on the same terms, with no actor session. It is the
    # last the campaign names.
    twentieth = ledger.authorize_development_round(20, by="user", note="the user's instruction of 2026-11-24 to Agent B after the review of round 18")

    assert twentieth["round"] == 20 and twentieth["episodes"] == 26 and twentieth["hours"] == 8
    assert ledger.development_round == 20 and ledger.development_round_ready is False
    # The instructions of 2026-11-24 and 2026-11-25 (PROJECT.md D67, D68): the frozen-transfer pilot of round 19 is the
    # clock's twenty-first, with one development episode: the look-only reset both preparation sessions are given.
    pilot = ledger.authorize_development_round(21, by="user", note="the user's instruction of 2026-11-25 to Agent B")

    assert pilot["round"] == 21 and pilot["episodes"] == 1 and pilot["hours"] == 8
    assert ledger.development_round == 21 and ledger.development_round_ready is False
    # The instruction of 2026-11-25 after the review of round 19 (PROJECT.md D69): the comparison on three conditions is
    # the clock's twenty-second, with three development episodes: the look-only resets both sessions are given.
    conditions = ledger.authorize_development_round(22, by="user", note="the user's instruction of 2026-11-25 to Agent B after the review of round 19")

    assert conditions["round"] == 22 and conditions["episodes"] == 3 and conditions["hours"] == 8
    assert ledger.development_round == 22 and ledger.development_round_ready is False
    # The instructions of 2026-11-25 (PROJECT.md D70 and D71): the learning cycle of three roles, and the paired test of the library.
    cycle = ledger.authorize_development_round(23, by="user", note="the user's instructions of 2026-11-25 to Agent B (D70, D71): one learning cycle")
    assert cycle["round"] == 23 and cycle["episodes"] == 40 and cycle["hours"] == 8
    test = ledger.authorize_development_round(24, by="user", note="the user's instructions of 2026-11-25 to Agent B (D70, D71): the paired test")
    assert test["round"] == 24 and test["episodes"] == 1 and ledger.development_round == 24 and ledger.development_round_ready is False
    # The decisions of 2026-11-26 and 2026-11-27 (PROJECT.md D73 to D79): the study of three learning tasks in turn, its
    # sealed comparison and its one conditional ablation are the last rounds the campaign names.
    study = [ledger.authorize_development_round(number, by="user", note="the user's decisions of 2026-11-26 and 2026-11-27 (D73 to D79)") for number in (25, 26, 27, 28, 29)]
    assert [(entry["round"], entry["hours"], entry["episodes"]) for entry in study] == [(25, 12, 40), (26, 16, 48), (27, 16, 48), (28, 16, 2), (29, 8, 2)]
    # The pilot of 2026-11-29 (PROJECT.md D83) is the round after the study.
    pilot = ledger.authorize_development_round(30, by="user", note="the user's instruction of 2026-11-29 (D83): register and run the pilot")
    assert (pilot["round"], pilot["hours"], pilot["episodes"]) == (30, 24, 40)
    # The independent trial of 2026-11-30 (PROJECT.md D88) is the round after the pilot.
    trial = ledger.authorize_development_round(31, by="user", note="the user's decision of 2026-11-30 (D88): the independent trial")
    assert (trial["round"], trial["hours"], trial["episodes"]) == (31, 24, 16)
    # The cycle of the third version of the harness (2026-12-01, PROJECT.md D89) is the round after it.
    cycle = ledger.authorize_development_round(32, by="user", note="the user's instruction of 2026-12-01 (D89): one complete cycle")
    assert (cycle["round"], cycle["hours"], cycle["episodes"]) == (32, 48, 60)
    # The continuation from the hand-over of the Curator's session 0068 (2026-12-02, PROJECT.md D93) is the round after it.
    continuation = ledger.authorize_development_round(33, by="user", note="the user's instruction of 2026-12-02 (D93): the continuation from 0068")
    assert (continuation["round"], continuation["hours"], continuation["episodes"]) == (33, 48, 24)
    # Framework 0.38.0: that round is the Curator's loop alone, and its terms let the first session of any role open it
    # (every round before it is opened by an Actor session or a reset and by nothing else).
    assert continuation["starts_at"] == "earlier_of_first_session_or_development_reset_after_readiness_checkpoint" and cycle["starts_at"] == "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint"
    ledger.declare_round_ready(by="operator", note="the CPU acceptance of the continuation", checkpoint=("whole suite", "CPU acceptance"), framework_version="0.38.0")
    assert ledger.development_round_started_at is None
    _session(ledger, role="curator", estimate=650_000, charged=1_000)
    opened = [entry for entry in ledger.entries if entry["entry"] == "development_round_start"][-1]
    assert (opened["round"], opened["reason"], opened["role"]) == (33, "first session of the round", "curator") and ledger.development_round_started_at == opened["starts_at"]
    # The comparison of first programs on a task that was never prepared (2026-12-03, PROJECT.md D96) is the round after the
    # continuation, and the last the campaign names. An Actor session or a reset opens it, as every round before the continuation.
    comparison = ledger.authorize_development_round(34, by="user", note="the user's decision of 2026-12-03 (D96): the comparison on a third task")
    assert (comparison["round"], comparison["hours"], comparison["episodes"], comparison["starts_at"]) == (34, 72, 4, "earlier_of_first_actor_session_or_development_reset_after_readiness_checkpoint")
    ledger.declare_round_ready(by="B", note="n", checkpoint=("a",), framework_version="0.40.1")
    ledger.start_development_reset("the one look of the comparison")
    pilot = ledger.authorize_development_round(35, by="user", note="the user's instruction of 2026-12-03 (D97): a pilot of three tasks that starts with an empty learned library")
    assert (pilot["round"], pilot["hours"], pilot["episodes"]) == (35, 336, 240)
    with pytest.raises(ValueError, match="does not name this round"):
        ledger.authorize_development_round(36, by="user", note="n")


def test_a_round_the_campaign_names_that_is_not_run_is_entered_as_such_and_the_round_after_it_is_the_next(tmp_path):
    """The paired test of the library that the campaign names as its twenty-fourth round "runs only if the released
    library changed". The library was retained, so nothing of that round ran: the ledger says so in an entry of its
    own, and no window, checkpoint or episode of that round exists. The round after it is then the next one."""
    ledger, path = _opened(tmp_path)
    _raised(ledger)
    for number in range(2, 24):
        ledger.authorize_development_round(number, by="user", note="n")
    _ready(ledger)
    with pytest.raises(ValueError, match="the next one"):
        ledger.authorize_development_round(25, by="user", note="n")          # the twenty-fourth is neither run nor entered as not run
    with pytest.raises(ValueError, match="the next one"):
        ledger.record_round_not_run(25, by="Agent A (operator)", note="n")
    with pytest.raises(ValueError, match="does not name this round"):
        ledger.record_round_not_run(40, by="Agent A (operator)", note="n")
    with pytest.raises(ValueError, match="who gave it"):
        ledger.record_round_not_run(24, by="Agent A (operator)", note=" ")

    entry = ledger.record_round_not_run(24, by="Agent A (operator)", note="the library was retained: the paired test was skipped as its own terms say")

    assert entry["entry"] == "development_round_not_run" and entry["round"] == 24 and entry["kept"] == ["earlier_clock_and_window", "token_charges", "episode_history"]
    # the round in force is still the twenty-third: its checkpoint and its window are what they were
    assert ledger.development_round == 23 and ledger.development_round_ready is True and ledger.summary()["development_rounds_not_run"] == [24]
    with pytest.raises(ValueError, match="the next one"):
        ledger.record_round_not_run(24, by="Agent A (operator)", note="again")
    with pytest.raises(ValueError, match="the next one"):
        ledger.authorize_development_round(24, by="user", note="n")          # a round entered as not run is not authorized afterwards
    first = ledger.authorize_development_round(25, by="user", note="the user's decisions of 2026-11-26 and 2026-11-27 (D73 to D79)")
    assert first["round"] == 25 and ledger.development_round == 25 and ledger.development_round_ready is False
    # read again from the file, the ledger is where it was
    again = UsageLedger.open(path, campaign=CAMPAIGN, clock=Clock(50.0 + 10 * HOUR))
    assert again.development_round == 25 and again.summary()["development_rounds_not_run"] == [24]


def test_the_charges_of_the_round_draw_on_the_same_balance(tmp_path):
    ledger, _ = _opened(tmp_path)
    _round(ledger)
    _ready(ledger)

    _session(ledger, estimate=600_000, charged=500_000)

    assert ledger.spent_tokens == 1_862_842 + 500_000 and ledger.remaining_tokens == 38_987_158
    with pytest.raises(LedgerRefusal) as refused:
        _session(ledger, estimate=38_987_159)
    assert refused.value.reasons == ("estimate_beyond_what_is_left",)
    with pytest.raises(LedgerRefusal) as planned:  # and formal work is held to the plan below the authorization (framework 0.32.0)
        _session(ledger, estimate=36_987_159)
    assert planned.value.reasons == ("estimate_beyond_the_formal_plan",)


# --------------------------------------------------------------------- the stages after development
def test_the_frozen_checks_have_a_window_of_their_own_that_starts_when_the_stage_is_entered(tmp_path):
    ledger, _ = _opened(tmp_path)
    _round(ledger)

    assert ledger.stage_window("frozen_checks") is None and ledger.stage_refusal("frozen_checks") == ()
    entry = ledger.enter_stage("frozen_checks", note="bundle frozen from drawer-dev-0006")

    assert entry["entry"] == "stage_start" and entry["stage"] == "frozen_checks" and entry["round"] == 2 and entry["minutes"] == 120
    assert entry["ends_at"] == entry["starts_at"] + 120 * 60
    assert ledger.enter_stage("frozen_checks", note="second check") == entry  # entered once: the window does not move
    assert ledger.stage_window("frozen_checks") == (entry["starts_at"], entry["ends_at"])
    ledger._clock.now += 119 * 60
    assert ledger.stage_refusal("frozen_checks") == ()
    ledger._clock.now += 2 * 60
    assert ledger.stage_refusal("frozen_checks") == ("stage_over:frozen_checks",)


def test_the_final_report_has_sixty_minutes_from_its_first_session(tmp_path):
    ledger, _ = _opened(tmp_path)
    _round(ledger)

    _session(ledger, phase="report", role="final_report")

    start, end = ledger.stage_window("final_report")
    assert end == start + 60 * 60
    ledger._clock.now += 61 * 60
    with pytest.raises(LedgerRefusal) as refused:
        _session(ledger, phase="report", role="final_report")
    assert refused.value.reasons == ("stage_over:final_report",)


def test_a_stage_is_one_the_campaign_names(tmp_path):
    ledger, _ = _opened(tmp_path)

    with pytest.raises(ValueError):
        ledger.enter_stage("celebration", note="n")


# ------------------------------------------------- a stage that was interrupted gets a fresh window by the user's word
def test_an_interrupted_stage_is_reopened_with_a_fresh_window_and_the_first_one_stays_on_record(tmp_path):
    ledger, _ = _opened(tmp_path)
    _round(ledger)
    first = ledger.enter_stage("final_report", note="first report session")
    ledger._clock.now += 12 * HOUR  # the machine was down
    assert ledger.stage_refusal("final_report") == ("stage_over:final_report",)

    again = ledger.reopen_stage("final_report", by="user", note="the user's instruction of 2026-11-14, item 2: a fresh 60-minute window")

    assert again["entry"] == "stage_start" and again["reopened"] is True and again["by"] == "user"
    assert again["previous_window"] == [first["starts_at"], first["ends_at"]] and again["round"] == first["round"]
    assert again["ends_at"] == again["starts_at"] + 60 * 60 and again["starts_at"] > first["ends_at"]
    assert ledger.stage_window("final_report") == (again["starts_at"], again["ends_at"]) and ledger.stage_refusal("final_report") == ()
    assert first in ledger.entries  # nothing of the first window is rewritten
    _session(ledger, phase="report", role="final_report")  # a report session starts inside the fresh window
    ledger._clock.now += 61 * 60
    assert ledger.stage_refusal("final_report") == ("stage_over:final_report",)


def test_a_stage_is_reopened_only_after_it_was_entered_and_with_who_said_so(tmp_path):
    ledger, _ = _opened(tmp_path)
    _round(ledger)

    with pytest.raises(ValueError):
        ledger.reopen_stage("final_report", by="user", note="n")  # never entered: there is nothing to reopen
    ledger.enter_stage("final_report", note="first")
    for by, note in (("", "n"), ("user", "")):
        with pytest.raises(ValueError):
            ledger.reopen_stage("final_report", by=by, note=note)
    with pytest.raises(ValueError):
        ledger.reopen_stage("celebration", by="user", note="n")


def test_the_development_entry_reopens_a_stage_that_ended_and_keeps_its_first_window(tmp_path, capsys):
    """The follow-up instruction of 2026-11-15, 09:49 CST, items 3 and 8: the frozen checks of a round get one more window
    for a registered set of further episodes; the window that ended stays on record as it was."""
    from friday_agent import development

    ledger, path = _opened(tmp_path)
    _round(ledger)
    first = ledger.enter_stage("frozen_checks", note="plan round-val-1")
    before = path.read_text().splitlines()
    arguments = ["stage-reopen", "--run-root", str(tmp_path / "run"), "--config-dir", str(tmp_path / "config"), "--ledger", str(path)]

    with pytest.raises(SystemExit):
        development.main([*arguments, "--by", "user", "--note", "n"])  # no stage named
    assert development.main([*arguments, "--stage", "frozen_checks", "--by", "user", "--note", "a registered extension"]) == 0

    told = json.loads(capsys.readouterr().out)
    assert told["entry"] == "stage_start" and told["stage"] == "frozen_checks" and told["reopened"] is True
    assert told["previous_window"] == [first["starts_at"], first["ends_at"]] and told["round"] == first["round"]
    assert told["minutes"] == 120.0 and told["by"] == "user" and told["note"] == "a registered extension"
    after = path.read_text().splitlines()
    assert after[: len(before)] == before and len(after) == len(before) + 1  # one line more, none changed


def test_the_development_entry_enters_a_round_as_not_run_and_changes_no_earlier_line(tmp_path, capsys):
    """The operator's command for a round whose own terms skip it (framework 0.32.0)."""
    from friday_agent import development

    ledger, path = _opened(tmp_path)
    _raised(ledger)
    for number in range(2, 24):
        ledger.authorize_development_round(number, by="user", note="n")
    before = path.read_text().splitlines()
    arguments = ["round-not-run", "--run-root", str(tmp_path / "run"), "--config-dir", str(tmp_path / "config"), "--ledger", str(path)]

    assert development.main([*arguments, "--round", "24", "--by", "Agent A (operator)", "--note", "the library was retained: the paired test was skipped as its own terms say"]) == 0

    told = json.loads(capsys.readouterr().out)
    assert told["entry"] == "development_round_not_run" and told["round"] == 24 and told["by"] == "Agent A (operator)"
    after = path.read_text().splitlines()
    assert after[: len(before)] == before and len(after) == len(before) + 1  # one line more, none changed
    assert UsageLedger.open(path, campaign=CAMPAIGN, clock=Clock(50.0 + 10 * HOUR)).development_rounds_not_run == (24,)
