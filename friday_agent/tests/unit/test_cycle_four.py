"""The fourth version of the cycle's harness (framework 0.41.0): its texts, its static checks and its fixed rules."""

from __future__ import annotations

from pathlib import Path

import pytest

from friday_agent import cycle_four, cycle_three, learning_cycle, quality_feedback, quality_principles
from friday_agent.campaign import load_campaign
from friday_agent.ledger import UNBOUNDED_TOKENS, LedgerRefusal, UsageLedger
from friday_agent.transfer_round import ACTOR_HARNESS_VERSIONS, DIAGNOSIS_FILE, LIBRARY_SCOPE_FILE, PRINCIPLES_OF_HARNESS, actor_harness, common_text, eighth_text, friday_text, second_text, sixth_text, as_second

CAMPAIGN = load_campaign(Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
LIMITS = {"step_budget": 2000, "settle_steps": 10, "wall_clock_s": 1800.0}
MODEL = "claude-opus-5-5"


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        self.now += 1.0
        return self.now


def _usage(tokens: int) -> dict:
    return {"input_tokens": tokens, "cache_creation_input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0}


# ----------------------------------------------------------------------------------- the account without a ceiling
def test_the_campaign_names_one_scoped_account_without_a_ceiling_and_a_round_for_it():
    accounts = CAMPAIGN["budget"]["scoped_accounts"]
    assert [account["name"] for account in accounts] == ["pilot-35"]
    assert accounts[0]["ceiling_tokens"] is None
    assert CAMPAIGN["development_clock"]["rounds"][-1]["round"] == 35


def test_a_scoped_session_is_charged_to_its_account_and_not_to_the_allowance(tmp_path):
    ledger = UsageLedger.open(tmp_path / "ledger.jsonl", campaign=CAMPAIGN, clock=Clock())
    with pytest.raises(ValueError, match="names no scoped account"):
        ledger.register_scope("another", by="the test", note="a note")
    ledger.register_scope("pilot-35", by="the test", note="a note")
    with pytest.raises(ValueError, match="already registered"):
        ledger.register_scope("pilot-35", by="the test", note="a note")
    before = ledger.spent_tokens
    assert ledger.room_tokens("pilot-35") == UNBOUNDED_TOKENS
    # An estimate beyond everything the campaign's allowance holds is no refusal for the account.
    session = ledger.start_session(role="actor", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=CAMPAIGN["budget"]["shared_tokens"] + 1, claude_code_version="x", diagnostic="pilot-35")
    ended = ledger.end_session(session, status="ok", usage=_usage(700_000), reconciled=True, raw={})
    assert ended["overrun_tokens"] == 0
    assert ledger.spent_tokens == before
    assert ledger.formal_spent_tokens == before and ledger.diagnostic_spent_tokens == 0
    assert ledger.scopes["pilot-35"] == {"ceiling_tokens": None, "bounded_by": CAMPAIGN["budget"]["scoped_accounts"][0]["bounded_by"], "spent_tokens": 700_000, "sessions": 1, "sessions_not_counted": 0}
    assert ledger.summary()["scopes"]["pilot-35"]["spent_tokens"] == 700_000
    reopened = UsageLedger.open(tmp_path / "ledger.jsonl", campaign=CAMPAIGN, clock=Clock())
    assert reopened.scopes["pilot-35"]["spent_tokens"] == 700_000 and reopened.spent_tokens == before


def test_a_session_of_the_allowance_is_held_to_it_as_before_beside_a_scoped_account(tmp_path):
    ledger = UsageLedger.open(tmp_path / "ledger.jsonl", campaign=CAMPAIGN, clock=Clock())
    ledger.register_scope("pilot-35", by="the test", note="a note")
    with pytest.raises(LedgerRefusal):
        ledger.start_session(role="actor", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=CAMPAIGN["budget"]["shared_tokens"] + 1, claude_code_version="x")
    with pytest.raises(LedgerRefusal):
        ledger.start_session(role="actor", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=1000, claude_code_version="x", diagnostic="not-registered")


# ----------------------------------------------------------------------------------- the Actor's texts of version 8
def _new_task(**pilot) -> str:
    common = common_text(language="<instruction>", limits=LIMITS, observation=("agentview.png",), runs=1, allowance_tokens=1_500_000, repair_sessions=1, native_starts=False, guarantee=True, principles=2, asking=quality_feedback.by_rule_text())
    text = friday_text(common=common, package_files=("common.py",), examples={}, notes=(), perception="P.", harness=8)
    return eighth_text(text, pilot={"phase": "first", "revision": 0, "revisions": 3, "library_scope": True, **pilot}, second=False, adaptation=False)


def _revision(*, adaptation: str | None = None, **pilot) -> str:
    common = sixth_text(second_text(language="<instruction>", limits=LIMITS, looks={"d51": ("agentview.png",)}, earlier_runs=("d51-0001",), runs=1, allowance_tokens=1_500_000, repair_sessions=1, development=True, expectations=True,
                                    pairs=True, principles=2, asking=quality_feedback.by_rule_text(), fifth=True, seventh=True, adaptation=adaptation))
    text = as_second(friday_text(common=common, package_files=("common.py",), examples={}, notes=(), perception="P.", harness=8, catalog_sentence=False), runs_before=1)
    return eighth_text(text, pilot={"phase": "first", "revision": 1, "revisions": 3, "library_scope": True, **pilot}, second=True, adaptation=adaptation is not None)


def test_version_8_is_a_version_of_the_actors_harness_with_the_two_principles():
    assert ACTOR_HARNESS_VERSIONS[-1] == 8 and PRINCIPLES_OF_HARNESS[8] == 2
    record, seventh = actor_harness(8), actor_harness(7)
    assert record["new_task_text_sha256"] != seventh["new_task_text_sha256"] and record["revision_text_sha256"] != seventh["revision_text_sha256"]
    assert record["diagnosis"]["file"] == DIAGNOSIS_FILE and record["library_scope_file"] == LIBRARY_SCOPE_FILE
    # Every text of an earlier version is what it was.
    assert seventh["new_task_text_sha256"] == "d3e07b73430b" + seventh["new_task_text_sha256"][12:]


def test_a_first_program_is_told_that_its_first_run_starts_from_the_start_it_is_shown():
    text = _new_task()
    assert "The first run of what you hand over starts from this start." in text
    assert "The frozen code runs once from the start you are shown." in text
    assert "At most\n   3 revision(s) follow, each run from the same start." in text
    assert "This session may use 1,500,000" in text and "All the sessions of this preparation together" not in text
    assert f"`{LIBRARY_SCOPE_FILE}`" in text and "## What you are told of quality" in text
    assert "quality_requests.json" not in text


def test_a_revision_of_a_first_program_is_told_which_it_is_and_the_last_writes_its_diagnosis():
    second = _revision(revision=2)
    assert "This is revision 2 of at most 3." in second and DIAGNOSIS_FILE not in second
    assert "what the host's evaluator answered about each of these runs" in second and "is told where a session asked" not in second
    last = _revision(revision=3, diagnosis=True)
    assert "## Before this last revision" in last and f"`/work/out/{DIAGNOSIS_FILE}`" in last
    after = _revision(phase="challenge", revision=1, revisions=2)
    assert "This is revision 1 of at most 2 after that." in after and "Before this last revision" not in after


def test_an_adaptation_of_version_8_says_nothing_of_revisions():
    text = _revision(adaptation="Connect the function.")
    assert "This is revision" not in text and "adaptation.json" in text and "what the host's evaluator answered about each of these runs" in text


def test_a_changed_sentence_of_the_earlier_text_is_noticed():
    with pytest.raises(ValueError, match="version 8"):
        eighth_text("a text that holds none of the sentences", pilot={"phase": "first", "revision": 0, "revisions": 3}, second=False, adaptation=False)


# ----------------------------------------------------------------------------------- the texts of the two other roles
def _proposer() -> str:
    operations = learning_cycle.Operations(starts=("d51",), movable=("a",), references=("a", "b"), max_offset_m=0.3, max_operations=2, max_trials_per_proposal=2)
    text = learning_cycle.proposer_text(language="<i>", requirements=(), operations=operations, records=("r1",), covered={"r1": "s"}, trigger=learning_cycle.REVIEW_TRIGGER, trials_left=4, allowance_tokens=1,
                                        quality=quality_principles.block((), 2), second=True, asking=quality_feedback.by_rule_text(), cases={"t": ["d51"]})
    return cycle_three.proposer_text(text)


def _curator(trigger: str = cycle_four.CURATOR_TRIGGER, **more) -> str:
    tasks = {"t12": {"language": "<i>", "earlier": {}, "records": {"r1": None}, "preferences": []}}
    limits = {"runs": 12, "proposer_requests": 0, "sessions_after_this": 2, "adaptations": 2, **more.pop("limits", {})}
    text = learning_cycle.curator_text(version="L0", package_files=("common.py", "README.md"), tasks=tasks, history=(), allowance_tokens=1, quality=quality_principles.block((), 2), second=True,
                                       asking=quality_feedback.by_rule_text(), trigger=trigger, limits=limits, **more)
    return cycle_three.curator_text(text, comparing=False)


def test_the_proposer_is_told_its_questions_and_what_a_proposal_of_a_trial_carries():
    text = cycle_four.proposer_text(_proposer(), {"number": 1, "questions": 2, "open": []})
    assert "at most 2 distinct question(s), one proposal for each; this is question 1" in text
    for field in ("`assumption`", "`predicts`", "`exercises`"):
        assert field in text
    assert "is still open" not in text.split("## The questions of this task")[1].split("## How your proposal is used")[0].replace("that your question is still open", "")
    assert "answered `violated` about\nit." in text and "quality_requests.json" not in text
    again = cycle_four.proposer_text(_proposer(), {"number": 2, "questions": 2, "open": [{"name": "q1", "question": "Q?", "run": "r1"}]})
    assert '`"retests": its name`' in again and '- `q1`: "Q?" (the run `r1`)' in again


def test_the_curator_is_told_its_candidates_the_rule_of_the_library_and_the_one_repair():
    text = cycle_four.curator_text(_curator(), {"candidates": 3, "second": None, "repair_left": True})
    assert "zero to 3 candidates" in text and "`candidates`" in text
    assert "3. **Decision.**" in text and "4. **Scope.**" in text and "Runs for publication" not in text and "Evidence level" not in text
    assert text.startswith("# Maintaining the shared skill library") and cycle_four.TRIGGER_WORDS[cycle_four.CURATOR_TRIGGER] in text
    back = cycle_four.curator_text(_curator("verification_results", returned=("c1",), limits={"revised_candidate": "awaits_validation"}), {"candidates": 3, "second": None, "repair_left": True})
    assert "you may repair it once, in one of two ways" in back and '`"repair": {"kind": "adapter", "task": name}`' in back
    used = cycle_four.curator_text(_curator("verification_results", returned=("c1",), limits={"revised_candidate": "awaits_validation"}), {"candidates": 3, "second": None, "repair_left": False})
    assert "Its one\nrepair has been made" in used
    second = cycle_four.curator_text(_curator(cycle_four.SECOND_TRIGGER), {"candidates": 3, "second": "it lost a run", "repair_left": False})
    assert "did not enter the library: it lost a run." in second


def test_no_text_of_the_fourth_version_names_a_task_a_thing_or_a_skill():
    words = ("bowl", "bottle", "drawer", "cabinet", "plate", "stove", "rim", "pinch", "grasp", "basket", "mug", "microwave")
    texts = " ".join([cycle_four.PROPOSER_SECTION, cycle_four.PROPOSER_OPEN, cycle_four.CURATOR_SECTION, cycle_four.CURATOR_SECOND, cycle_four.CURATOR_REPAIR, cycle_four.CURATOR_NO_REPAIR, cycle_four.CURATOR_DECISION,
                      *cycle_four.TRIGGER_WORDS.values(), quality_feedback.by_rule_text(), cycle_four.scope_text((), common_file="common.py")]).lower()
    assert [word for word in words if word in texts] == []


# ----------------------------------------------------------------------------------- the static checks
def test_a_diagnosis_names_runs_it_was_given_with_a_stretch_of_their_record():
    good = {"evidence": [{"run": "d51-0001", "steps": [10, 40], "shows": "the hand stops short"}], "diagnosis": "d", "change": "c", "expect": "e"}
    assert cycle_four.diagnosis_refusals(good, runs={"d51-0001": 300}) == []
    assert cycle_four.diagnosis_refusals(None, runs={"d51-0001": 300})
    assert any("`run`" in line for line in cycle_four.diagnosis_refusals({**good, "evidence": [{"run": "other", "steps": [1, 2], "shows": "x"}]}, runs={"d51-0001": 300}))
    assert any("`steps`" in line for line in cycle_four.diagnosis_refusals({**good, "evidence": [{"run": "d51-0001", "steps": [40, 400], "shows": "x"}]}, runs={"d51-0001": 300}))
    assert any("`expect`" in line for line in cycle_four.diagnosis_refusals({**good, "expect": " "}, runs={"d51-0001": 300}))


def _proposal(**more) -> dict:
    return {"decision": "trial", "trials": [{"name": "case-a", "kind": "case"}, {"name": "control-a", "kind": "control"}], "assumption": "the thing stands alone",
            "predicts": [{"trial": "case-a", "completed": False, "principle_1": "violated", "principle_2": "met", "because": "b"}, {"trial": "control-a", "completed": True, "principle_1": "met", "principle_2": "met", "because": "b"}],
            "exercises": ["place"], **more}


def test_a_proposal_of_a_trial_says_what_it_predicts_and_which_skills_its_question_is_about():
    assert cycle_four.proposal_refusals(_proposal(), skills=["pick", "place"], open_questions=[]) == []
    assert cycle_four.proposal_refusals({"decision": "stop"}, skills=[], open_questions=[]) == []
    assert any("`exercises`" in line for line in cycle_four.proposal_refusals(_proposal(exercises=["other"]), skills=["pick", "place"], open_questions=[]))
    assert any("says nothing of the trial `control-a`" in line for line in cycle_four.proposal_refusals(_proposal(predicts=_proposal()["predicts"][:1]), skills=["place"], open_questions=[]))
    assert any("`principle_2`" in line for line in cycle_four.proposal_refusals(_proposal(predicts=[{**_proposal()["predicts"][0], "principle_2": "undetermined"}, _proposal()["predicts"][1]]), skills=["place"], open_questions=[]))
    assert any("`retests`" in line for line in cycle_four.proposal_refusals(_proposal(retests="q1"), skills=["place"], open_questions=[]))
    assert cycle_four.proposal_refusals(_proposal(retests="q1"), skills=["place"], open_questions=["q1"]) == []


def _candidate(rank: int = 1, **more) -> dict:
    return {"rank": rank, "name": f"c{rank}", "kind": "operation", "responsibility": "r", "records": ["r1"], "shared": "s", "local": "l", **more}


def test_the_candidates_of_a_task_are_ranked_backed_by_records_and_at_most_three():
    assert cycle_four.candidates_refusals({"decision": "template", "candidates": [_candidate(1), _candidate(2)]}, records=["r1"]) == []
    assert cycle_four.candidates_refusals({"decision": "retain", "candidates": []}, records=["r1"]) == []
    assert cycle_four.candidates_refusals({"decision": "retain"}, records=["r1"])
    assert any("at most 3" in line for line in cycle_four.candidates_refusals({"decision": "template", "candidates": [_candidate(n) for n in range(1, 5)]}, records=["r1"]))
    assert any("`rank`" in line for line in cycle_four.candidates_refusals({"decision": "template", "candidates": [_candidate(2)]}, records=["r1"]))
    assert any("no run you were given" in line for line in cycle_four.candidates_refusals({"decision": "template", "candidates": [_candidate(1, records=["r9"])]}, records=["r1"]))
    assert any("`kind`" in line for line in cycle_four.candidates_refusals({"decision": "template", "candidates": [_candidate(1, kind="a whole policy")]}, records=["r1"]))
    assert any("lists the candidate its package implements" in line for line in cycle_four.candidates_refusals({"decision": "template", "candidates": []}, records=["r1"]))
    assert any("`candidates` is empty" in line for line in cycle_four.candidates_refusals({"decision": "retain", "candidates": [_candidate(1)]}, records=["r1"]))
    # A return may keep the library as it is and leave its candidates listed: the next of them may then be tried.
    assert cycle_four.candidates_refusals({"decision": "retain", "candidates": [_candidate(1), _candidate(2)], "verdicts": [{"check": "c1"}]}, records=["r1"]) == []


def test_a_return_reads_reliance_and_confirmation_for_every_copy_that_ran_and_may_leave_them_undetermined():
    item = {"task": "t12", "relied": "yes", "relied_why": "w", "confirmed": "undetermined", "confirmed_why": "w"}
    assert cycle_four.reading_refusals({"consolidation": [item]}, ["t12"]) == []
    assert cycle_four.reading_refusals({}, []) == []
    assert any("says nothing of the task `t13`" in line for line in cycle_four.reading_refusals({"consolidation": [item]}, ["t12", "t13"]))
    assert any("`confirmed`" in line for line in cycle_four.reading_refusals({"consolidation": [{**item, "confirmed": "probably"}]}, ["t12"]))


def test_a_repair_of_an_adapter_names_one_adapted_task_and_is_made_once():
    asked = {"repair": {"kind": "adapter", "task": "t12"}, "adaptations": [{"task": "t12", "what": "w"}]}
    assert cycle_four.repair_refusals(asked, adapted=["t12", "t13"], left=True) == []
    assert cycle_four.repair_refusals({}, adapted=["t12"], left=False) == []
    assert cycle_four.repair_refusals(asked, adapted=["t12"], left=False) == ["`repair`: the one repair of this candidate has been made"]
    assert cycle_four.repair_refusals({**asked, "adaptations": []}, adapted=["t12"], left=True)
    assert cycle_four.repair_refusals({"repair": {"kind": "shared_code", "task": "t12"}}, adapted=["t12"], left=True)


# ----------------------------------------------------------------------------------- the fixed rules
def test_a_first_program_is_frozen_revised_or_stopped_by_the_registered_outcome():
    assert cycle_four.first_judgement(valid=True, primary=True, revisions=0) == "frozen"
    assert cycle_four.first_judgement(valid=True, primary=True, revisions=3) == "frozen"
    assert [cycle_four.first_judgement(valid=True, primary=False, revisions=n) for n in range(4)] == ["revise", "revise", "revise", "stopped"]
    assert cycle_four.first_judgement(valid=False, primary=None, revisions=1) == "no_valid_run"


def test_a_trial_says_whether_the_prediction_held_and_whether_the_question_is_still_open():
    predicted = {"trial": "case-a", "completed": False, "principle_1": "violated", "principle_2": "met"}
    held = cycle_four.trial_reading(predicted=predicted, completed=False, answers={"1": "violated", "2": "met"}, executed={"pick": 1, "place": 1}, exercises=["place"], signs=["task_not_completed"])
    assert held["prediction_held"] is True and held["question_open"] is False and held["counterexample"] is True and held["exercised"] == ["place"]
    upstream = cycle_four.trial_reading(predicted=predicted, completed=False, answers={"1": "violated", "2": "met"}, executed={"pick": 1}, exercises=["place"], signs=["task_not_completed"])
    assert upstream["question_open"] is True and upstream["counterexample"] is True
    otherwise = cycle_four.trial_reading(predicted=predicted, completed=True, answers={"1": "met", "2": "met"}, executed={"place": 1}, exercises=["place"], signs=[])
    assert otherwise["prediction_held"] is False and otherwise["differs_in"] == ["completed", "principle_1"] and otherwise["question_open"] is False
    undetermined = cycle_four.trial_reading(predicted=predicted, completed=False, answers={"1": "violated", "2": "undetermined"}, executed={"place": 1}, exercises=["place"], signs=["task_not_completed"])
    assert undetermined["prediction_held"] is None


def test_the_matched_runs_of_a_candidate_are_what_the_librarys_rule_reads():
    from friday_agent import library

    pairs = [{"task": "t12", "start": "d51", "parent_ok": True, "candidate_ok": True, "parent_missing": False, "runs": {"published": "p1", "candidate": "c1"}}]
    told = cycle_four.release_inputs(pairs, {"hold": [{"run": "c1", "task": "t12", "start": "d51", "ok": True}]})
    assert told["effects"] == {"hold": ["c1"]} and told["scope"]["hold"]["tasks_it_ran_in_with_the_primary_outcome_met"] == ["t12"]
    decide = lambda inputs: library.decide(identical=False, static_refusals=[], acceptance=inputs["acceptance"], regression=[], effects=inputs["effects"], required=inputs["required"])["decision"]  # noqa: E731
    assert decide(told) == "publish"
    lost = cycle_four.release_inputs([{**pairs[0], "candidate_ok": False}], {"hold": [{"run": "c1", "task": "t12", "start": "d51", "ok": False}]})
    assert decide(lost) == "reject"
    never_ran = cycle_four.release_inputs(pairs, {"hold": []})
    assert decide(never_ran) == "keep_as_candidate"
    missing = cycle_four.release_inputs([{**pairs[0], "candidate_ok": None, "runs": {"published": "p1", "candidate": None}}], {"hold": []})
    assert decide(missing) == "keep_as_candidate"
    assert decide(cycle_four.release_inputs([], {})) == "keep_as_candidate"


def test_the_record_of_scope_tells_every_entry_the_same_way_and_an_empty_library_as_empty():
    assert "holds no entry beside the common file" in cycle_four.scope_text((), common_file="common.py")
    text = cycle_four.scope_text([{"name": "hold", "is": "a function", "file": "steady.py", "tasks": ["Put the thing there"], "starts": 2, "since": "L1"}], common_file="common.py")
    assert '`hold` (a function, `steady.py`, in the library since version L1): it has run in 1 task(s)' in text and '"Put the thing there"' in text
    assert "says nothing of where else it holds" in text


def test_the_record_of_the_fourth_version_holds_the_users_numbers():
    record = cycle_four.record()
    assert record["limits"] == {"first_revisions": 3, "questions": 2, "challenge_revisions": 2, "candidates": 3, "repairs": 1, "retests_of_an_open_question": 1, "corrections_of_a_refused_hand_over": 1}
    assert set(cycle_four.TRIGGER_WORDS) <= set(learning_cycle.CURATOR_TRIGGERS)
