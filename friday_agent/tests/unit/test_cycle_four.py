"""The fourth version of the cycle's harness (framework 0.41.0): its texts, its static checks and its fixed rules."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from friday_agent import cycle_four, cycle_three, learning_cycle, quality_feedback, quality_principles
from friday_agent.campaign import load_campaign
from friday_agent.ledger import UNBOUNDED_TOKENS, LedgerRefusal, UsageLedger
from friday_agent.transfer_round import ACTOR_HARNESS_VERSIONS, DIAGNOSIS_FILE, LIBRARY_SCOPE_FILE, NEUTRAL_OF_HARNESS, PRINCIPLES_OF_HARNESS, REUSE_FILE, actor_harness, common_text, eighth_text, friday_text, second_text, sixth_text, as_second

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
    assert [account["name"] for account in accounts] == ["pilot-35", "video-review-36", "video-feedback-37-a", "video-feedback-37-b", "video-rgbd-38-a", "video-rgbd-38-b"]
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


def test_the_account_of_the_blinded_review_has_a_ceiling_and_leaves_the_campaigns_allowance_alone(tmp_path):
    """Framework 0.42.5 (PROJECT.md D102): one session of a reviewer, charged to an account of its own that has a ceiling."""
    assert CAMPAIGN["experiment"]["roles"][-1] == "video_reviewer"
    named = CAMPAIGN["budget"]["scoped_accounts"][1]
    assert named["name"] == "video-review-36" and named["ceiling_tokens"] == 3_000_000
    ledger = UsageLedger.open(tmp_path / "ledger.jsonl", campaign=CAMPAIGN, clock=Clock())
    ledger.register_scope("video-review-36", by="the test", note="a note")
    before = ledger.spent_tokens
    assert ledger.room_tokens("video-review-36") == 3_000_000
    with pytest.raises(LedgerRefusal) as refused:
        ledger.start_session(role="video_reviewer", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=3_000_001, claude_code_version="x", diagnostic="video-review-36")
    assert refused.value.reasons == ("estimate_beyond_the_scoped_account",)
    session = ledger.start_session(role="video_reviewer", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=3_000_000, claude_code_version="x", diagnostic="video-review-36")
    ledger.end_session(session, status="ok", usage=_usage(1_200_000), reconciled=True, raw={})
    assert ledger.scopes["video-review-36"]["spent_tokens"] == 1_200_000 and ledger.room_tokens("video-review-36") == 1_800_000
    assert ledger.spent_tokens == before and "pilot-35" not in ledger.scopes


def test_the_two_sessions_of_the_second_review_have_an_account_each_with_the_same_ceiling(tmp_path):
    """Framework 0.42.6 (PROJECT.md D104): two sessions with the same budget; neither draws on what the other left."""
    first, second = CAMPAIGN["budget"]["scoped_accounts"][2:4]
    assert (first["name"], second["name"]) == ("video-feedback-37-a", "video-feedback-37-b")
    assert first["ceiling_tokens"] == second["ceiling_tokens"] and type(first["ceiling_tokens"]) is int and first["ceiling_tokens"] > 0
    ceiling = first["ceiling_tokens"]
    ledger = UsageLedger.open(tmp_path / "ledger.jsonl", campaign=CAMPAIGN, clock=Clock())
    for name in (first["name"], second["name"]):
        ledger.register_scope(name, by="the test", note="a note")
    before = ledger.spent_tokens
    session = ledger.start_session(role="video_reviewer", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=ceiling, claude_code_version="x", diagnostic=first["name"])
    ledger.end_session(session, status="ok", usage=_usage(ceiling - 1000), reconciled=True, raw={})
    assert ledger.room_tokens(first["name"]) == 1000 and ledger.room_tokens(second["name"]) == ceiling
    with pytest.raises(LedgerRefusal):
        ledger.start_session(role="video_reviewer", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=1001, claude_code_version="x", diagnostic=first["name"])
    session = ledger.start_session(role="video_reviewer", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=ceiling, claude_code_version="x", diagnostic=second["name"])
    ledger.end_session(session, status="ok", usage=_usage(5000), reconciled=True, raw={})
    assert ledger.room_tokens(second["name"]) == ceiling - 5000 and ledger.spent_tokens == before


def test_the_two_reviewers_of_the_third_review_have_an_account_each_that_eight_sessions_draw_on(tmp_path):
    """Framework 0.42.7 (PROJECT.md D106, D107): one session an episode; the sessions of a reviewer share its account and nothing else."""
    first, second = CAMPAIGN["budget"]["scoped_accounts"][4:6]
    assert (first["name"], second["name"]) == ("video-rgbd-38-a", "video-rgbd-38-b")
    assert first["ceiling_tokens"] == second["ceiling_tokens"] == 6_500_000
    ledger = UsageLedger.open(tmp_path / "ledger.jsonl", campaign=CAMPAIGN, clock=Clock())
    for name in (first["name"], second["name"]):
        ledger.register_scope(name, by="the test", note="a note")
    before = ledger.spent_tokens
    for index in range(8):
        for name, used in ((first["name"], 250_000), (second["name"], 700_000)):
            session = ledger.start_session(role="video_reviewer", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=used, claude_code_version="x", diagnostic=name)
            ledger.end_session(session, status="ok", usage=_usage(used), reconciled=True, raw={})
        assert ledger.room_tokens(first["name"]) == 6_500_000 - 250_000 * (index + 1) and ledger.room_tokens(second["name"]) == 6_500_000 - 700_000 * (index + 1)
    assert ledger.spent_tokens == before
    with pytest.raises(LedgerRefusal):
        ledger.start_session(role="video_reviewer", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=900_001, claude_code_version="x", diagnostic=second["name"])


def test_the_ceiling_of_a_reviewers_account_is_raised_by_an_amendment_the_campaign_names(tmp_path):
    """Framework 0.42.8 (PROJECT.md D108): the ceiling of each of the two accounts is raised once, by an entry of its own; every charge stays."""
    ledger = UsageLedger.open(tmp_path / "ledger.jsonl", campaign=CAMPAIGN, clock=Clock())
    for name in ("video-rgbd-38-a", "video-rgbd-38-b", "video-feedback-37-a"):
        ledger.register_scope(name, by="the test", note="a note")
    session = ledger.start_session(role="video_reviewer", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=400_000, claude_code_version="x", diagnostic="video-rgbd-38-b")
    ledger.end_session(session, status="ok", usage=_usage(400_000), reconciled=True, raw={})
    before = ledger.spent_tokens
    with pytest.raises(ValueError):
        ledger.amend_scope_ceiling("video-rgbd-38-b", 8_000_000, by="the test", note="a note")  # not a step the campaign names
    with pytest.raises(ValueError):
        ledger.amend_scope_ceiling("video-feedback-37-a", 7_500_000, by="the test", note="a note")  # the campaign names none for it
    with pytest.raises(ValueError):
        ledger.amend_scope_ceiling("pilot-35", 7_500_000, by="the test", note="a note")  # not registered here
    entry = ledger.amend_scope_ceiling("video-rgbd-38-b", 7_500_000, by="the test", note="a note")
    assert (entry["from_tokens"], entry["to_tokens"], entry["charged_before"]) == (6_500_000, 7_500_000, 400_000)
    assert ledger.room_tokens("video-rgbd-38-b") == 7_100_000 and ledger.room_tokens("video-rgbd-38-a") == 6_500_000 and ledger.spent_tokens == before
    with pytest.raises(ValueError):
        ledger.amend_scope_ceiling("video-rgbd-38-b", 7_500_000, by="the test", note="a note")  # once
    again = UsageLedger.open(tmp_path / "ledger.jsonl", campaign=CAMPAIGN, clock=Clock())
    assert again.scopes["video-rgbd-38-b"]["ceiling_tokens"] == 7_500_000 and again.scopes["video-rgbd-38-b"]["spent_tokens"] == 400_000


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
    assert 8 in ACTOR_HARNESS_VERSIONS and PRINCIPLES_OF_HARNESS[8] == 2      # framework 0.43.0 added version 9 (test_cycle_five.py)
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


def test_a_library_without_a_helper_file_is_told_without_one_and_a_part_says_what_it_takes_from_the_library():
    common = common_text(language="<instruction>", limits=LIMITS, observation=("agentview.png",), runs=1, allowance_tokens=1_500_000, repair_sessions=1, native_starts=False, guarantee=True, principles=2, asking=quality_feedback.by_rule_text())
    text = friday_text(common=common, package_files=("README.md", "library.py", "skill_model.json", "package.json"), examples={}, notes=(), perception="P.", harness=8)
    cold = eighth_text(text, pilot={"phase": "first", "revision": 0, "revisions": 3, "library_scope": True, "cold": True, "reuse": True}, second=False, adaptation=False)
    assert "common.py" not in cold and "These files are the skill library as it stands for this task." in cold
    assert "code of your part may call such a function by its name;" in cold
    assert f"`{REUSE_FILE}`" in cold and "an entry you leave unused needs no word" in cold
    empty = eighth_text(text, pilot={"phase": "first", "revision": 0, "revisions": 3, "library_scope": True, "cold": True}, second=False, adaptation=False)
    assert REUSE_FILE not in empty
    assert NEUTRAL_OF_HARNESS[8] == 2 and NEUTRAL_OF_HARNESS[7] == 1


def test_the_cold_library_holds_no_skill_no_function_and_no_helper(tmp_path):
    from friday_agent import common_package, library, skill_package

    told = common_package.cold_library(tmp_path / "cold")
    assert told["functions"] == [] and told["shared_skills"] == []
    assert sorted(path.name for path in (tmp_path / "cold").iterdir()) == ["README.md", "library.py", "package.json", "skill_model.json"]
    assert library.package_functions(tmp_path / "cold") == {} and skill_package.shared_entries(tmp_path / "cold") == {}
    assert skill_package.is_assembled(skill_package.assemble(tmp_path / "cold", "def f():\n    return 1\n"))


def test_the_second_version_of_the_neutral_skeleton_shows_where_each_part_belongs_and_names_nothing_of_a_scene():
    from friday_agent import neutral_materials

    files = neutral_materials.files(2)
    program, model = files["skeleton/program.py"], json.loads(files["skeleton/skill_model.json"])
    for word in ("OBSERVATION", "PRECONDITION", "PREDICTED EFFECT", "EXECUTION", "CHECK"):
        assert word in program
    skill = model["skills"][0]
    assert (skill["candidates"], skill["conditions"][0]["check"], skill["effects"][0]["predict"], skill["execute"], skill["checks"]["completion"], skill["checks"]["deviation"]) == (
        "act_candidates", "act_ready", "act_predict", "act_execute", "act_completion", "act_deviation")
    assert all(f"def {name}(" in program for name in ("observe", "goal_reached", "act_candidates", "act_ready", "act_predict", "act_execute", "act_completion", "act_deviation"))
    text = " ".join(files[name] for name in ("README.md", "skeleton/program.py", "skeleton/skill_model.json")).lower()
    assert [word for word in neutral_materials.WORDS_OF_THE_SCENES if word in text.split()] == []
    assert files["tools.py"] == neutral_materials.files(1)["tools.py"] and neutral_materials.record(1) != neutral_materials.record(2)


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


def test_the_curator_is_told_the_frontier_its_candidates_the_one_item_it_verifies_and_the_one_repair():
    text = cycle_four.curator_text(_curator(), {"candidates": 3, "earlier": False, "second": None, "repair_left": True})
    assert "zero to 3 new candidates" in text and "`candidates`" in text and "`ranking`" in text and "`why_first`" in text and f"`{cycle_four.FRONTIER_FILE}`" in text
    assert "is not changed in place" in text and "verified or not" in text and "`reviews`" not in text
    assert "3. **What the library holds next.**" in text and "4. **Evidence.**" in text and "Runs for publication" not in text and "Evidence level" not in text
    assert text.startswith("# Maintaining the shared skill library") and cycle_four.TRIGGER_WORDS[cycle_four.CURATOR_TRIGGER] in text
    later = cycle_four.curator_text(_curator(), {"candidates": 3, "earlier": True, "second": None, "repair_left": True})
    assert "### What this task did with the earlier entries" in later and "`reviews`" in later
    back = cycle_four.curator_text(_curator("verification_results", returned=("c1",), limits={"revised_candidate": "awaits_validation"}), {"candidates": 3, "earlier": False, "second": None, "repair_left": True})
    assert "With the\noutcome `defect` you may repair it once in this round" in back and '`"repair": {"kind": "adapter", "task": name}`' in back and "`attribution_unresolved`" in back
    used = cycle_four.curator_text(_curator("verification_results", returned=("c1",), limits={"revised_candidate": "awaits_validation"}), {"candidates": 3, "earlier": False, "second": None, "repair_left": False})
    assert "The one repair\nof this round has been made" in used
    second = cycle_four.curator_text(_curator(cycle_four.SECOND_TRIGGER), {"candidates": 3, "earlier": False, "second": {"why": "a copy lost a run", "item": "a-check"}, "repair_left": False})
    assert "did not hold: a copy lost a run. This session is opened for the second\nitem of the same ranking, `a-check`." in second


def test_no_text_of_the_fourth_version_names_a_task_a_thing_or_a_skill():
    words = ("bowl", "bottle", "drawer", "cabinet", "plate", "stove", "rim", "pinch", "grasp", "basket", "mug", "microwave")
    from friday_agent import sequence
    from friday_agent.transfer_round import REUSE_BULLET

    texts = " ".join([cycle_four.PROPOSER_SECTION, cycle_four.PROPOSER_OPEN, cycle_four.CURATOR_SECTION, cycle_four.CURATOR_REVIEWS, cycle_four.CURATOR_SECOND, cycle_four.CURATOR_REPAIR, cycle_four.CURATOR_NO_REPAIR,
                      cycle_four.CURATOR_DECISION, *cycle_four.TRIGGER_WORDS.values(), quality_feedback.by_rule_text(), cycle_four.scope_text(()), cycle_four.frontier_text({}, languages={}), sequence.CHOICE_TEXT, REUSE_BULLET]).lower()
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


def _candidate(name: str = "steady-hold", **more) -> dict:
    return {"name": name, "kind": "operation", "when_needed": "w", "responsibility": "r", "caller_decides": "c", "records": ["r1"], "callable": "hold_steady", **more}


def _handed(**more) -> dict:
    return {"decision": "template", "candidates": [_candidate(), _candidate("rest-check", kind="check", callable=None)], "ranking": ["steady-hold"], "why_first": "w", "would_change": "c", **more}


def test_new_candidates_say_what_they_predict_and_name_their_code_or_none_and_at_most_three():
    check = lambda handed, **more: cycle_four.candidates_refusals(handed, records=["r1"], callable_names=["hold_steady"], known={}, **more)  # noqa: E731
    assert check(_handed()) == []
    assert check({"decision": "retain", "candidates": [], "ranking": []}) == []
    assert check({"decision": "retain", "candidates": [_candidate("an-idea", callable=None)], "ranking": []}) == []        # an idea without code is a result as it stands
    assert check({"decision": "retain"})
    assert any("at most 3" in line for line in check(_handed(candidates=[_candidate(f"c{n}") for n in range(4)], ranking=[])))
    assert any("`when_needed`" in line for line in check(_handed(candidates=[_candidate(when_needed=" ")])))
    assert any("no run you were given" in line for line in check(_handed(candidates=[_candidate(records=["r9"])])))
    assert any("`kind`" in line for line in check(_handed(candidates=[_candidate(kind="a whole policy")])))
    assert any("`callable`" in line for line in check(_handed(candidates=[_candidate(callable="not_in_the_package")])))
    assert any("`name`" in line for line in check(_handed(candidates=[_candidate("Steady Hold")])))
    assert any("`ranking`" in line for line in check(_handed(ranking=["someone-else"])))
    assert any("`why_first`" in line for line in check(_handed(why_first=" ")))
    frozen = {"names": ["steady-hold", "rest-check"], "ranking": ["steady-hold"]}
    assert check(_handed(), frozen=frozen) == [] and any("stay as your first hand-over" in line for line in check(_handed(ranking=["rest-check", "steady-hold"]), frozen=frozen))


def test_earlier_entries_are_reviewed_and_may_be_ranked_by_their_id_without_using_a_new_candidate():
    known = {"t01-c1": {"open": True, "callable": "hold_steady"}, "t01-c2": {"open": False, "callable": None}}
    review = {"id": "t01-c1", "need_arose": "yes", "implementation_ran": "no", "caller_relied": "no", "independently_confirmed": "undetermined", "why": "the task wrote its own", "non_use": "open"}
    check = lambda handed: cycle_four.candidates_refusals(handed, records=["r1"], callable_names=["hold_steady", "other"], known=known)  # noqa: E731
    handed = _handed(candidates=[_candidate("another", callable="other")], ranking=["t01-c1", "another"], reviews=[review, {**review, "id": "t01-c2"}])
    assert check(handed) == []
    assert any("says nothing of the earlier entry `t01-c2`" in line for line in check({**handed, "reviews": [review]}))
    assert any("`non_use`" in line for line in check({**handed, "reviews": [{**review, "non_use": ""}, {**review, "id": "t01-c2"}]}))
    assert any("`ranking`" in line for line in check({**handed, "ranking": ["t01-c2"]}))       # an entry whose claims are closed is not ranked again
    assert any("no other candidate and no earlier entry" in line for line in check({**handed, "candidates": [_candidate("t01-c1")]}))


def test_one_item_is_verified_actively_and_every_check_is_about_it():
    callable_of = {"steady-hold": "hold_steady", "rest-check": None, "t01-c1": "old_entry"}
    checks = [{"id": "c1", "skill": "hold_steady", "route": "evaluator"}]
    assert cycle_four.verification_refusals({"checks": checks, "adaptations": [{"task": "t1"}]}, item="steady-hold", callable_of=callable_of) == []
    assert cycle_four.verification_refusals({"checks": [], "adaptations": []}, item=None, callable_of=callable_of) == []
    assert cycle_four.verification_refusals({"checks": checks, "adaptations": []}, item=None, callable_of=callable_of)
    assert any("needs code" in line for line in cycle_four.verification_refusals({"checks": checks}, item="rest-check", callable_of=callable_of))
    assert any("is about the one item" in line for line in cycle_four.verification_refusals({"checks": [{"id": "c2", "skill": "old_entry", "route": "evaluator"}]}, item="steady-hold", callable_of=callable_of))
    assert any("is verified by runs" in line for line in cycle_four.verification_refusals({"checks": []}, item="steady-hold", callable_of=callable_of))
    # A carried entry is verified the same way: a dedicated backtest is the one active verification of its round.
    assert cycle_four.verification_refusals({"checks": [{"id": "c3", "skill": "old_entry", "route": "evaluator"}]}, item="t01-c1", callable_of=callable_of) == []


def test_the_outcome_of_a_return_follows_what_the_runs_show_and_a_repair_goes_with_a_defect():
    check = lambda outcome, **more: cycle_four.outcome_refusals({"outcome": outcome, **more.pop("handed", {})}, **{"lost": False, "code_changed": False, "repair_left": True, **more})  # noqa: E731
    assert check("supported") == [] and check("attribution_unresolved") == [] and check("no_supported_repair") == [] and check("no_supported_repair", lost=True) == []
    assert check("it went well") and check("supported", lost=True) and check("attribution_unresolved", lost=True)
    assert check("defect", code_changed=True) == [] and check("defect", handed={"repair": {"kind": "adapter", "task": "t1"}}) == []
    assert any("a defect is repaired" in line for line in check("defect"))
    assert any("has been made" in line for line in check("defect", code_changed=True, repair_left=False))
    assert any("not both" in line for line in check("defect", code_changed=True, handed={"repair": {"kind": "adapter", "task": "t1"}}))
    assert any("stay as they were tested" in line for line in check("supported", code_changed=True))


def test_an_entry_is_not_changed_in_place_and_a_package_holds_what_its_entries_need():
    assert cycle_four.package_refusals(parent={"hold": "a"}, candidate={"hold": "a"}, reached=["hold", "helper", "new_one"], defined=["hold", "helper", "new_one"], entries=["hold", "new_one"]) == []
    assert cycle_four.package_refusals(parent={"hold": "a"}, candidate={}, reached=["new_one"], defined=["new_one"], entries=["new_one"]) == []      # an entry may be withdrawn by leaving it out
    assert any("not changed in place" in line for line in cycle_four.package_refusals(parent={"hold": "a"}, candidate={"hold": "b"}, reached=["hold"], defined=["hold"], entries=["hold"]))
    assert any("no entry of it reaches" in line for line in cycle_four.package_refusals(parent={}, candidate={}, reached=["new_one"], defined=["new_one", "whole_task_program"], entries=["new_one"]))
    assert cycle_four.package_refusals(parent={}, candidate={}, reached=[], defined=[], entries=[]) == []


def test_what_a_part_says_it_takes_from_the_library_is_checked_against_its_files():
    check = lambda handed: cycle_four.reuse_refusals(handed, entries=["hold", "a_skill"], calls=["hold"], registers=["a_skill"], defines=["place_execute", "my_hold"])  # noqa: E731
    assert check([]) == []
    assert check([{"entry": "hold", "use": "called", "where": "place_execute"}, {"entry": "a_skill", "use": "called", "where": "skill_model.json"}]) == []
    assert check([{"entry": "hold", "use": "adapted", "where": "my_hold", "changed": "holds twice as long, because the thing swings"}]) == []
    assert check({"entry": "hold"}) and check([{"entry": "not_of_the_library", "use": "called"}]) and check([{"entry": "hold", "use": "looked at"}])
    assert any("no code of your part calls it" in line for line in cycle_four.reuse_refusals([{"entry": "hold", "use": "called"}], entries=["hold"], calls=[], registers=[], defines=[]))
    assert any("`where`" in line for line in check([{"entry": "hold", "use": "adapted", "where": "nowhere", "changed": "x"}]))
    assert any("`changed`" in line for line in check([{"entry": "hold", "use": "adapted", "where": "my_hold"}]))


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


def test_what_the_runs_show_of_an_item_is_recorded_by_task_and_stays_with_the_version():
    pair = {"task": "t1", "start": "d51", "parent_ok": True, "candidate_ok": True, "runs": {"published": "p1", "candidate": "c1"}}
    ran = [{"run": "c1", "task": "t1", "start": "d51", "ok": True}]
    assert cycle_four.evidence_of([pair], ran, called_by_the_copy={"t1": True})["t1"]["status"] == "verified"
    assert cycle_four.evidence_of([{**pair, "candidate_ok": False}], [{**ran[0], "ok": False}], called_by_the_copy={"t1": True})["t1"]["status"] == "check_failed"
    # A run was made and the record cannot show the entry running (a function that calls no tool): undetermined, not failed.
    assert cycle_four.evidence_of([pair], [], called_by_the_copy={"t1": True})["t1"]["status"] == "execution_undetermined"
    assert cycle_four.evidence_of([pair], [], called_by_the_copy={"t1": False})["t1"]["status"] == "unverified"
    assert cycle_four.evidence_of([{**pair, "candidate_ok": None}], [], called_by_the_copy={"t1": True})["t1"]["status"] == "unverified"
    two = cycle_four.evidence_of([pair, {**pair, "task": "t2", "candidate_ok": False, "runs": {"published": "p2", "candidate": "c2"}}], ran, called_by_the_copy={"t1": True, "t2": True})
    assert (two["t1"]["status"], two["t2"]["status"]) == ("verified", "check_failed") and two["t2"]["lost"][0]["start"] == "d51"
    # A run both the part and the copy fail decides nothing.
    assert cycle_four.evidence_of([{**pair, "parent_ok": False, "candidate_ok": False}], [], called_by_the_copy={"t1": False})["t1"]["status"] == "unverified"


def test_the_record_given_to_a_preparation_tells_every_callable_entry_the_same_way_and_an_empty_library_as_empty():
    assert "holds no function and no skill yet" in cycle_four.scope_text(())
    entries = [
        {"name": "hold", "is": "a function", "file": "steady.py", "version": "abc123def456", "since": "L1", "depends_on": ["helper"], "from": "Put the thing there", "evidence": {"Put the thing there": {"status": "verified", "starts": ["d51", "d52"]}}},
        {"name": "rest", "is": "a function", "file": "steady.py", "version": "999999999999", "since": "L1", "depends_on": [], "from": "Put the thing there", "evidence": {}},
    ]
    text = cycle_four.scope_text(entries)
    assert "`hold` (a function, `steady.py`): version `abc123def456`, in the library since L1. It depends on: `helper`." in text and "verified:" in text and "(2 start(s))" in text
    assert "`rest` (a function, `steady.py`)" in text and "unverified: no run was made to verify it" in text and "nothing else of the library" in text
    assert "says nothing of another" in text and "recommend" not in text


def test_code_made_from_the_library_is_found_by_its_statements_and_code_written_anew_is_not():
    library_source = "def hold(steps):\n    a = start(steps)\n    b = middle(a)\n    c = finish(b)\n    d = settle(c)\n    e = report(d)\n    return e\n"
    copied = "def my_hold(n, extra):\n    x = start(n)\n    y = middle(x)\n    z = finish(y)\n    w = settle(z)\n    v = report(w)\n    more(extra)\n    return v\n"
    anew = "def my_hold(n):\n    for _ in range(n):\n        wait()\n    return True\n"
    found = cycle_four.derived(copied, {"steady.py": library_source})
    assert [(item["function_of_the_part"], item["function_of_the_library"], item["consecutive_statements_alike"] >= 5) for item in found] == [("my_hold", "hold", True)]
    assert cycle_four.derived(anew, {"steady.py": library_source}) == []


def test_the_frontier_is_told_to_the_curator_with_ideas_code_uses_and_evidence():
    entries = {
        "t01-c1": {"id": "t01-c1", "name": "steady-hold", "kind": "operation", "task": "t01", "session": "0101", "proposed_with_library": "L0", "prediction": {"when_needed": "w", "responsibility": "r", "caller_decides": "c", "records": ["r1"]},
                   "callable": "hold", "versions": [{"library": "L1", "name": "hold", "file": "steady.py", "is": "a function", "implementation_sha256": "a" * 64, "depends_on": []}],
                   "evidence": {"t01": {"status": "verified", "starts": ["d51"], "version": "a" * 64, "by": "a copy", "outcome": "supported", "relied": "yes", "confirmed": "undetermined"}},
                   "uses": {"t02": {"program": "0202", "declared": [{"entry": "hold", "use": "called", "where": "place_execute"}], "read": {"called_by": ["place_execute"], "registered": False, "derived": []}, "runs_reached": ["x1"]}},
                   "reviews": [], "rounds": [{"task": "t01", "session": "0101", "place": 1, "verified_actively": True, "outcome": "supported"}], "withdrawn": None},
        "t01-c2": {"id": "t01-c2", "name": "rest-check", "kind": "check", "task": "t01", "session": "0101", "proposed_with_library": "L0", "prediction": {"when_needed": "w", "responsibility": "r", "caller_decides": "c", "records": ["r1"]},
                   "callable": None, "versions": [], "evidence": {}, "uses": {}, "reviews": [], "rounds": [], "withdrawn": None},
    }
    text = cycle_four.frontier_text(entries, languages={"t01": "Put the thing there"})
    assert "## `t01-c1`: steady-hold (operation)" in text and "version `aaaaaaaaaaaa`" in text and "`verified`" in text and "called by `place_execute`" in text and "`x1`" in text
    assert "code: none. It was put forward as an idea" in text and "No candidate has been put forward yet." in cycle_four.frontier_text({}, languages={})


def test_the_record_of_the_fourth_version_holds_the_users_numbers():
    record = cycle_four.record()
    assert record["limits"] == {"first_revisions": 3, "questions": 2, "challenge_revisions": 2, "candidates": 3, "repairs": 1, "retests_of_an_open_question": 1, "corrections_of_a_refused_hand_over": 1}
    assert record["outcomes"] == ["supported", "attribution_unresolved", "defect", "no_supported_repair"] and record["evidence"] == ["verified", "check_failed", "unverified", "execution_undetermined"]
    assert set(cycle_four.TRIGGER_WORDS) <= set(learning_cycle.CURATOR_TRIGGERS)


# ----------------------------------------------------------------------------------- framework 0.42.2: late ideas, dated notes, the identity of code
def test_an_idea_without_code_may_follow_the_frozen_candidates_only_where_a_late_idea_may():
    frozen = {"names": ["steady-hold", "rest-check"], "ranking": ["steady-hold"]}
    check = lambda handed, **more: cycle_four.candidates_refusals(handed, records=["r1"], callable_names=["hold_steady"], known={}, frozen=frozen, **more)  # noqa: E731
    later = _handed(candidates=[*_handed()["candidates"], _candidate("seen-in-the-runs", kind="check", callable=None)])
    assert any("stay as your first hand-over" in line for line in check(later))                       # as before, where the registration does not say so
    assert check(later, late=True) == []
    # More than the task may put forward is no refusal: what is beyond it is kept as a note.
    assert check(_handed(candidates=[*_handed()["candidates"], *[_candidate(f"idea-{n}", callable=None) for n in range(3)]]), late=True) == []
    assert any("an idea without code" in line for line in check(_handed(candidates=[*_handed()["candidates"], _candidate("with-code")]), late=True))
    assert any("stay as your first hand-over" in line and "may be added after them" in line for line in check(_handed(candidates=[_candidate("seen-in-the-runs", callable=None), *_handed()["candidates"]]), late=True))
    assert any("stay as your first hand-over" in line for line in check({**later, "ranking": ["seen-in-the-runs"]}, late=True))


def test_a_dated_note_is_put_forward_in_a_first_hand_over_and_an_earlier_idea_is_given_code_under_its_id():
    known = {"t01-c2": {"open": True, "callable": None}}
    review = {"id": "t01-c2", "need_arose": "yes", "implementation_ran": "no", "caller_relied": "no", "independently_confirmed": "undetermined", "why": "w", "non_use": "open"}
    check = lambda handed, **more: cycle_four.candidates_refusals(handed, records=["r1"], callable_names=["hold_steady", "rest"], known=known, late=True, notes=["t01-n1"], **more)  # noqa: E731
    handed = _handed(candidates=[_candidate("from-a-note", **{"from_note": "t01-n1"})], ranking=["from-a-note", "t01-c2"], reviews=[review], implements={"t01-c2": "rest"})
    assert check(handed) == []
    assert any("`from_note`" in line for line in check({**handed, "candidates": [_candidate("from-a-note", **{"from_note": "t01-n9"})]}))
    assert any("`from_note`" in line for line in check({**handed, "candidates": [_candidate("a", **{"from_note": "t01-n1"}), _candidate("b", **{"from_note": "t01-n1"})], "ranking": []}))
    assert any("`implements`" in line for line in check({**handed, "implements": {"t01-c2": "not_in_the_package"}}))
    assert any("`implements`" in line for line in check({**handed, "implements": {"t01-c9": "rest"}}))
    # Neither is open to a hand-over after the first of a round, nor where the registration does not say `late_ideas`.
    frozen = {"names": ["from-a-note"], "ranking": ["from-a-note", "t01-c2"]}
    assert any("`from_note`" in line for line in check(handed, frozen=frozen)) and any("`implements`" in line for line in check(handed, frozen=frozen))
    assert any("`from_note`" in line for line in cycle_four.candidates_refusals(handed, records=["r1"], callable_names=["hold_steady", "rest"], known=known))
    # The item that is verified takes its code from `implements` (the driver gives it with the entries' own).
    assert cycle_four.verification_refusals({"checks": [{"id": "a", "skill": "rest", "route": "evaluator"}], "adaptations": [{"task": "t02"}]}, item="t01-c2", callable_of={"t01-c2": "rest"}) == []


def test_the_curator_is_told_of_late_ideas_and_notes_only_where_the_registration_says_so():
    told = {"candidates": 3, "earlier": True, "second": None, "repair_left": True}
    plain, late = cycle_four.curator_text(_curator(), told), cycle_four.curator_text(_curator(), {**told, "late": True})
    assert "An idea that comes late" not in plain and plain == cycle_four.curator_text(_curator(), {**told, "late": False})
    assert "### An idea that comes late, and your dated notes" in late and '`"from_note": the note\'s ID`' in late and "`implements`" in late and "unverified idea without code" in late
    assert late.index("### An idea that comes late") < late.index("### When the runs come back") and late.replace(cycle_four.CURATOR_LATE.format(candidates=3, frontier=cycle_four.FRONTIER_FILE), "") == plain


def test_the_frontier_tells_a_late_idea_and_the_notes_to_the_curator_and_neither_to_the_choice_of_a_task():
    idea = {"id": "t01-c2", "name": "seen-late", "kind": "check", "task": "t01", "session": "0105", "proposed_with_library": "L0", "prediction": {"when_needed": "when it is needed", "responsibility": "r", "caller_decides": "c", "records": ["r1"]},
            "callable": None, "versions": [], "evidence": {}, "uses": {}, "reviews": [], "rounds": [], "withdrawn": None, "proposed_at": 1_796_000_000.0, "entered_at": 1_796_003_600.0, "late": {"session": "0105", "after": "0101"}}
    code = {**idea, "id": "t01-c1", "name": "steady-hold", "kind": "operation", "callable": "hold", "versions": [{"library": "L1", "name": "hold", "file": "steady.py", "is": "a function", "implementation_sha256": "a" * 64, "depends_on": []}],
            "prediction": {**idea["prediction"], "when_needed": "when a thing is set down"}}
    code.pop("late")
    note = {"id": "t01-n1", "task": "t01", "session": "0105", "proposed_at": 1_796_000_000.0, "entered_at": 1_796_000_000.0, "nominated_as": None,
            "words": {"name": "kept-as-a-note", "kind": "precondition", "when_needed": "before a release", "responsibility": "r", "caller_decides": "c", "records": ["r1"]}}
    entries = {"t01-c1": code, "t01-c2": idea}
    assert cycle_four.idea_only(idea) and not cycle_four.idea_only(code)
    for_curator = cycle_four.frontier_text(entries, languages={"t01": "Put the thing there"}, notes=[note])
    assert "an unverified idea without code that came late: proposed in session 0105 on " in for_curator and "entered on the frontier on " in for_curator and "It is in no ranking of that round" in for_curator
    assert "# Your dated notes" in for_curator and "## `t01-n1`: kept-as-a-note (precondition)" in for_curator and "before a release" in for_curator
    for_choice = cycle_four.frontier_text(entries, languages={"t01": "Put the thing there"}, notes=[note], for_choice=True)
    assert "## `t01-c1`: steady-hold (operation)" in for_choice and "seen-late" not in for_choice and "kept-as-a-note" not in for_choice and "when it is needed" not in for_choice and "dated notes" not in for_choice
    assert "No candidate with code has been put forward yet." in cycle_four.frontier_text({"t01-c2": idea}, languages={}, notes=[note], for_choice=True)
    # Without notes and without a late idea the text is what it was.
    assert "dated notes" not in cycle_four.frontier_text({"t01-c1": code}, languages={"t01": "x"}) and "came late" not in cycle_four.frontier_text({"t01-c1": code}, languages={"t01": "x"})


def _package(tmp_path: Path, name: str, source: str) -> Path:
    package = tmp_path / name
    package.mkdir()
    (package / "library.py").write_text(source, encoding="utf-8")
    (package / "skill_model.json").write_text(json.dumps({"schema": 1, "skills": []}), encoding="utf-8")
    (package / "README.md").write_text("# A library\n", encoding="utf-8")
    (package / "package.json").write_text(json.dumps({"schema": 1, "name": name, "files": ["library.py"]}), encoding="utf-8")
    return package


def test_a_constant_a_function_does_not_name_leaves_its_identity_by_the_rule_named_and_changes_it_by_the_rule_of_before(tmp_path):
    from friday_agent import library

    first = "import math\nLIB_A = 0.5\n\n\ndef lib_one(x):\n    return math.floor(x) + LIB_A\n"
    added = first + "LIB_B = 0.25\n\n\ndef lib_two(x):\n    return lib_one(x) + LIB_B\n"
    changed = added.replace("LIB_A = 0.5", "LIB_A = 0.75")
    one, two, three = _package(tmp_path, "one", first), _package(tmp_path, "two", added), _package(tmp_path, "three", changed)
    assert library.identity_rule_now() == "all" and library.function_sha256(one, "lib_one") != library.function_sha256(two, "lib_one")      # the rule of 0.39.0, and the default
    with library.identity_rule("named"):
        assert library.identity_rule_now() == "named"
        assert library.function_sha256(one, "lib_one") == library.function_sha256(two, "lib_one")          # a constant of another function, added beside it
        assert library.function_sha256(two, "lib_one") != library.function_sha256(three, "lib_one")        # a constant it names, changed
        assert library.function_sha256(two, "lib_two") != library.function_sha256(three, "lib_two")        # and what reaches it changes with it
        assert library.entry_identity(one, "lib_one") == library.function_sha256(one, "lib_one")
        named = library.function_sha256(one, "lib_one")
    # Where every constant of the file is named, the two rules tell the same identity: what is on record stays what it was.
    assert library.identity_rule_now() == "all" and library.function_sha256(one, "lib_one") == named
    with pytest.raises(ValueError):
        with library.identity_rule("some other rule"):
            pass
    assert library.identity_rule_now() == "all"


def test_a_function_reached_through_a_name_the_file_binds_is_part_of_the_identity_where_bound_names_are_followed(tmp_path):
    # Framework 0.45.0 (PROJECT.md D115): an entry reaches its helper through a name its file binds at the top level, and a revision changes the helper alone.
    from friday_agent import library

    first = "def lib_count(steps):\n    return max(0, int(steps))\n\n\ncounting = lib_count\n\n\ndef lib_hold(steps):\n    return counting(steps)\n"
    revised = first.replace("return max(0, int(steps))", "return max(0, int(steps)) * 0")
    added = first + "LIB_B = 2\n\n\ndef lib_twice(steps):\n    return max(0, int(steps)) * LIB_B\n"
    table = "def lib_count(steps):\n    return max(0, int(steps))\n\n\nTABLE = {\"count\": lib_count}\n\n\ndef lib_hold(steps):\n    return TABLE[\"count\"](steps)\n"
    one, two, three, four = (_package(tmp_path, name, source) for name, source in (("one", first), ("two", revised), ("three", added), ("four", table)))
    five = _package(tmp_path, "five", table.replace("return max(0, int(steps))", "return max(0, int(steps)) * 0"))
    # As every earlier version of the harness tells it: the helper is no part of the entry's identity, and a change of it alone leaves the identity as it was.
    for rule in library.IDENTITY_RULES:
        with library.identity_rule(rule):
            assert not library.bound_names_now() and library.function_sha256(one, "lib_hold") == library.function_sha256(two, "lib_hold") and library.reaches(one, "lib_hold") == ["lib_hold"]
            assert library.dependencies(one, "lib_hold")["functions_named_by_a_counted_statement_and_not_reached"] == ["lib_count"]
            assert "functions_reached_through_a_counted_statement" not in library.dependencies(one, "lib_hold")
    for rule in library.IDENTITY_RULES:
        with library.identity_rule(rule, bound_names=True):
            assert library.bound_names_now()
            assert library.function_sha256(one, "lib_hold") != library.function_sha256(two, "lib_hold")          # the helper changed: another implementation
            assert library.function_sha256(four, "lib_hold") != library.function_sha256(five, "lib_hold")        # and through a table of functions as well
            assert library.reaches(one, "lib_hold") == ["lib_count", "lib_hold"] and library.reaches(four, "lib_hold") == ["lib_count", "lib_hold"]
            told = library.dependencies(one, "lib_hold")
            assert told["functions_reached_through_a_counted_statement"] == ["lib_count"] and told["functions_named_by_a_counted_statement_and_not_reached"] == []
            assert library.function_sha256(one, "lib_count") != library.function_sha256(two, "lib_count")
    with library.identity_rule("named", bound_names=True):
        # An addition the entry does not name leaves its identity as it was.
        assert library.function_sha256(one, "lib_hold") == library.function_sha256(three, "lib_hold") and library.function_sha256(one, "lib_count") == library.function_sha256(three, "lib_count")
    assert not library.bound_names_now() and library.identity_rule_now() == "all"
    # A function that names its helper itself is reached as it always was, and its identity is the same with and without the new rule.
    direct = _package(tmp_path, "six", "def lib_count(steps):\n    return max(0, int(steps))\n\n\ndef lib_hold(steps):\n    return lib_count(steps)\n")
    plain = library.function_sha256(direct, "lib_hold")
    with library.identity_rule("all", bound_names=True):
        assert library.function_sha256(direct, "lib_hold") == plain


# ----------------------------------------------------------------------------------- framework 0.42.3: a claim of scope about a function entry
def test_a_claim_of_scope_may_be_about_a_function_only_where_the_registration_says_so():
    claim = {"skill": "lib_check", "restriction": "trust its report only when the hand has settled", "shows": "executed_not_verified", "records": ["r1"]}
    refused = learning_cycle.scope_refusals([claim], skills=["a_shared_skill"], records=["r1"], package_dir=None)
    assert refused == ["claim of scope 1: `skill` is a shared skill of the package"]                       # as before
    assert learning_cycle.scope_refusals([claim], skills=["a_shared_skill"], records=["r1"], package_dir=None, functions=["lib_check"]) == []
    assert learning_cycle.scope_refusals([{**claim, "skill": "lib_other"}], skills=[], records=["r1"], package_dir=None, functions=["lib_check"]) == ["claim of scope 1: `skill` is a shared skill of the package or a function it defines"]


def test_a_claim_about_a_function_is_read_from_whether_the_same_code_ran():
    traces = {
        "ran": {"skills": {}, "function_implementations": {"lib_check": "a" * 64}, "function_calls": {"lib_check": 2}},
        "idle": {"skills": {}, "function_implementations": {"lib_check": "a" * 64}, "function_calls": {"lib_check": 0}},
        "other": {"skills": {}, "function_implementations": {"lib_check": "b" * 64}, "function_calls": {"lib_check": 1}},
        "without": {"skills": {}},
    }
    read = lambda records, shows: learning_cycle.scope_results([{"skill": "lib_check", "restriction": "r", "shows": shows, "records": records}], implementations={}, traces=traces, functions={"lib_check": "a" * 64})[0]  # noqa: E731
    told = read(["ran"], "executed_not_verified")
    assert told["supported"] and told["of_a_function"] and told["same_implementation"] == ["ran"] and "what it returned is not read" in told["the_host_establishes"]
    assert read(["ran"], "verified")["supported"]                 # said of a function that ran, it is taken as said: the host confirms no effect of a function
    assert not read(["ran", "idle"], "executed_not_verified")["supported"] and read(["ran", "idle"], "executed_not_verified")["contradicting"] == [{"run": "idle", "shows": "not_selected"}]
    assert read(["idle"], "not_selected")["supported"]
    assert not read(["ran", "other"], "executed_not_verified")["supported"] and read(["ran", "other"], "executed_not_verified")["another_implementation"] == ["other"]
    assert read(["without"], "executed_not_verified")["status"] == "not_supported_by_the_records_named"
    # A claim about a shared skill is read as before, from the planner's rows.
    skill = {"s": {"skills": {"place": {"executed": 1, "verified": 1}}, "implementations": {"place": "c" * 64}}}
    assert learning_cycle.scope_results([{"skill": "place", "restriction": "r", "shows": "verified", "records": ["s"]}], implementations={"place": "c" * 64}, traces=skill, functions={"lib_check": "a" * 64})[0]["supported"]


def test_a_claim_about_a_function_is_read_by_three_states_where_the_host_tells_what_its_record_shows():
    # Framework 0.45.0 (PROJECT.md D115): observed, not executed by a watch of the whole run, or undetermined; a record that shows neither supports no claim.
    a = "a" * 64
    traces = {
        "seen": {"skills": {}, "function_implementations": {"lib_check": a}, "function_calls": {"lib_check": 1}, "function_execution": {"lib_check": {"state": "observed", "why": "the host recorded 1 entry into its code in the package"}}},
        "watched": {"skills": {}, "function_implementations": {"lib_check": a}, "function_calls": {"lib_check": 0}, "function_execution": {"lib_check": {"state": "not_executed", "why": "the host watched its code through the whole run"}}},
        "older": {"skills": {}, "function_implementations": {"lib_check": a}, "function_calls": {"lib_check": 0}, "function_execution": {"lib_check": {"state": "undetermined", "why": "that run has no record of the calls into the library"}}},
    }
    read = lambda records, shows: learning_cycle.scope_results([{"skill": "lib_check", "restriction": "r", "shows": shows, "records": records}], implementations={}, traces=traces, functions={"lib_check": a})[0]  # noqa: E731
    assert read(["seen"], "executed_not_verified")["supported"] and read(["watched"], "not_selected")["supported"]
    assert read(["watched"], "executed_not_verified")["contradicting"] == [{"run": "watched", "shows": "not_selected"}] and read(["seen"], "not_selected")["contradicting"] == [{"run": "seen", "shows": "executed_not_verified"}]
    for shows in ("executed_not_verified", "not_selected"):      # a record that cannot show either way supports neither claim, and contradicts neither
        told = read(["older"], shows)
        assert (told["supported"], told["status"], told["contradicting"], told["consistent"]) == (False, "not_supported_by_the_records_named", [], [])
        assert told["undetermined"] == [{"run": "older", "why": "that run has no record of the calls into the library"}]
    assert not read(["seen", "older"], "executed_not_verified")["supported"] and read(["seen", "older"], "executed_not_verified")["status"] == "not_supported_by_the_records_named"
    assert read(["watched", "older"], "executed_not_verified")["status"] == "contradicted_by_a_record_named"      # a record that shows otherwise is told first
    assert "a record that shows neither that it ran nor, by a watch of the whole run, that it did not, supports no claim" in read(["seen"], "executed_not_verified")["the_host_establishes"]


def test_the_frontier_tells_each_run_with_the_program_the_library_the_start_and_what_it_was_made_for():
    # Framework 0.45.0 (PROJECT.md D115): the records a candidate was put forward from, the runs of its verification, and the runs of a later task's own program.
    def origin(run, task, program, kind, start, made_for, **more):
        return {"run": run, "cycle": "p", "task": task, "start": start, "case": start, "kind": kind, "made_for": made_for, "check": None, "program": program, "program_is": "program", "adapted_to": None, "copied_from": None,
                "library": "p-L0", "library_version": "L0", "valid": True, **more}

    first = origin("p-d53-0081", "t01", "0081", "ordinary", "d53", "the ordinary start the host drew (no role chose it)")
    side = origin("p-hold-1-t01-d51-p", "t01", "0081", "check", "d51", "the check `hold-1` of the Curator about `hold`", check="hold-1")
    copy = origin("p-hold-1-t01-d51-c", "t01", "0084", "check", "d51", "the check `hold-1` of the Curator about `hold`", check="hold-1", program_is="copy", adapted_to="p-c1", copied_from="0081", library="p-c1", library_version="L1")
    used = [origin("q-d51-0090", "t02", "0090", "baseline", "d51", "the Actor's development, from the start its first program was written for", library="p-c1", library_version="L1", execution="observed", entries=1, met=True),
            origin("q-d54-0090", "t02", "0090", "ordinary", "d54", "the ordinary start the host drew (no role chose it)", library="p-c1", library_version="L1", execution="observed", entries=1, met=False),
            origin("q-d02-0090", "t02", "0090", "trial", "d52", "a trial of the Proposer (case)", library="p-c1", library_version="L1", execution="not_executed", entries=0, met=True)]
    claims = {"replacement": {"state": "preserved", "pending": None, "preserved": [{"start": "d51", "check": "hold-1", "eligible_by": "p-d51-0081", "original": "p-hold-1-t01-d51-p", "copy": "p-hold-1-t01-d51-c", "why": "w"}],
                              "lost": [], "undetermined": [], "not_tested": []},
              "execution_in_the_runs_of_a_copy": {"observed": ["p-hold-1-t01-d51-c"], "not_executed": [], "undetermined": []}, "execution_why": {}, "execution_entries": {"p-hold-1-t01-d51-c": 1}, "copies": {"p-hold-1-t01-d51-c": "0084"},
              "a_copy_completed_the_task": {"met": ["p-hold-1-t01-d51-c"], "of": ["p-hold-1-t01-d51-c"]}, "challenge": {"preserved": [], "lost": [], "undetermined": [], "not_tested": []}}
    entry = {"id": "t01-c1", "name": "steady-hold", "kind": "operation", "task": "t01", "session": "0083", "proposed_with_library": "L0", "callable": "hold", "withdrawn": None, "reviews": [],
             "prediction": {"when_needed": "w", "responsibility": "r", "caller_decides": "c", "records": ["p-d53-0081"], "records_told": [first]},
             "versions": [{"library": "L1", "name": "hold", "file": "steady.py", "is": "a function", "implementation_sha256": "a" * 64, "depends_on": []}],
             "evidence": {"t01": {"status": "replacement_preserved", "claims": claims, "version": "a" * 64, "by": "a copy of the task's part adapted to it, in the verification of the round of t01; one repair (shared_code)", "outcome": "defect",
                                  "outcome_stated_before_the_repair": True, "use": [], "callers": ["0084"], "runs": [side, copy]}},
             "uses": {"t02": {"program": "0090", "declared": [], "read": {"called_by": ["act"], "named": True}, "runs_reached": ["q-d51-0090", "q-d54-0090"], "runs": used}},
             "rounds": [{"task": "t01", "session": "0083", "place": 1, "verified_actively": True, "outcome": "defect", "outcome_stated_before_the_repair": True}]}
    told = cycle_four.frontier_text({"t01-c1": entry}, languages={"t01": "Put the thing there"})
    assert "Three kinds of run stand behind an entry, and they are told apart." in told and "A run has one ID and was made once: where several lines cite it, they read the same episode" in told
    assert ("- the records it was put forward from (runs made before the library held it, so none of them ran it): `p-d53-0081` (the program of `t01` (session 0081), with the library at L0, from `d53`; "
            "made as the ordinary start the host drew (no role chose it))") in told
    assert "; the outcome its session stated before that repair, of what had run until then: defect (no session stated an outcome of what ran after it):" in told
    assert ("  - the runs of this verification, each once: `p-hold-1-t01-d51-p` (the program of `t01` (session 0081), with the library at L0, from `d51`; made as the check `hold-1` of the Curator about `hold`); "
            "`p-hold-1-t01-d51-c` (a copy of the program of `t01` that a session adapted to the candidate `p-c1` (session 0084, copied from the program of session 0081), with the library at L1, from `d51`; "
            "made as the check `hold-1` of the Curator about `hold`).") in told
    assert ("  - runs of `t02`'s own program that reached it (2 of 3 run(s) of that program with this version of the library), each with what it was made for: "
            "`q-d51-0090` (the program of `t02` (session 0090), with the library at L1, from `d51`; made as the Actor's development, from the start its first program was written for); "
            "`q-d54-0090` (the program of `t02` (session 0090), with the library at L1, from `d54`; made as the ordinary start the host drew (no role chose it)), in which the task was not completed with both requirements met.") in told
    assert "  - runs of that program in which the host's record does not show it running: `q-d02-0090` (the program of `t02` (session 0090), with the library at L1, from `d52`; made as a trial of the Proposer (case)): `not executed`." in told
    assert "- in the ranking of `t01` (session 0083): place 1; verified actively; outcome: defect, stated before the one repair of the round" in told
    assert "Runs of that program that reached it:" not in told      # the one line of before, which named runs and nothing of where they come from
    # A record of an earlier version of the harness, which keeps no origin, is told as it was.
    old = {**entry, "prediction": {key: value for key, value in entry["prediction"].items() if key != "records_told"}, "evidence": {}, "uses": {"t02": {key: value for key, value in entry["uses"]["t02"].items() if key != "runs"}}, "rounds": []}
    before = cycle_four.frontier_text({"t01-c1": old}, languages={"t01": "Put the thing there"})
    assert "- the records the prediction rests on: `p-d53-0081`" in before and "Runs of that program that reached it: `q-d51-0090`, `q-d54-0090`." in before and "Three kinds of run" not in before


def test_the_curator_is_told_that_a_claim_may_be_about_a_function_only_where_the_registration_says_so():
    told = {"candidates": 3, "earlier": True, "second": None, "repair_left": True}
    plain, with_functions = cycle_four.curator_text(_curator(), told), cycle_four.curator_text(_curator(), {**told, "function_scopes": True})
    assert cycle_four.SCOPE_SKILL_OLD in plain and cycle_four.SCOPE_SKILL_NEW not in plain
    assert cycle_four.SCOPE_SKILL_NEW in with_functions and "Of a function, a record shows one thing" in with_functions
    assert with_functions.replace(cycle_four.SCOPE_SKILL_NEW, cycle_four.SCOPE_SKILL_OLD).replace(cycle_four.SCOPE_CODE_NEW, cycle_four.SCOPE_CODE_OLD) == plain


def test_a_narrowing_is_told_with_the_entry_of_the_frontier_it_is_about():
    entry = {"id": "t01-c1", "name": "steady-hold", "kind": "operation", "task": "t01", "session": "0101", "proposed_with_library": "L0", "prediction": {"when_needed": "w", "responsibility": "r", "caller_decides": "c", "records": ["r1"]},
             "callable": "hold", "versions": [], "evidence": {}, "uses": {}, "reviews": [], "rounds": [], "withdrawn": None,
             "narrowings": [{"task": "t03", "session": "0303", "restriction": "Trust its report only after the hand has settled.", "shows": "executed_not_verified", "records": ["x1", "x2"]}]}
    text = cycle_four.frontier_text({"t01-c1": entry}, languages={"t01": "x"})
    assert "- narrowed by a claim of scope after `t03` (session 0303): Trust its report only after the hand has settled. The records it rests on: `x1`, `x2`." in text


# ----------------------------------------------------------------------------------- framework 0.42.4: a candidate put forward from a note, repeated
def test_a_candidate_put_forward_from_a_note_is_repeated_as_it_was_in_a_later_hand_over_of_its_round():
    first = _handed(candidates=[_candidate("from-a-note", **{"from_note": "t01-n1"})], ranking=["from-a-note"])
    check = lambda handed, **more: cycle_four.candidates_refusals(handed, records=["r1"], callable_names=["hold_steady"], known={}, late=True, **more)  # noqa: E731
    assert check(first, notes=["t01-n1"]) == []                                      # the first hand-over of the round: the note is open
    frozen = {"names": ["from-a-note"], "ranking": ["from-a-note"], "from_notes": {"from-a-note": "t01-n1"}}
    assert check(first, frozen=frozen, notes=[]) == []                               # a return repeats it as it was: the note is put forward by now, and that is no refusal
    assert check(_handed(candidates=[_candidate("from-a-note")], ranking=["from-a-note"]), frozen=frozen, notes=[]) == []      # or says no word of the note
    assert any("stays as your first hand-over of this round gave it (`t01-n1`)" in line for line in check(_handed(candidates=[_candidate("from-a-note", **{"from_note": "t01-n2"})], ranking=["from-a-note"]), frozen=frozen, notes=["t01-n2"]))
    plain = {"names": ["steady-hold", "rest-check"], "ranking": ["steady-hold"], "from_notes": {}}
    assert any("it named none" in line for line in check(_handed(candidates=[_candidate(**{"from_note": "t01-n1"}), _candidate("rest-check", kind="check", callable=None)]), frozen=plain, notes=["t01-n1"]))
    # An idea added after the first hand-over of a round is put forward from no note: a note is put forward in a first hand-over.
    later = _handed(candidates=[_candidate("from-a-note", **{"from_note": "t01-n1"}), _candidate("added-late", callable=None, **{"from_note": "t01-n2"})], ranking=["from-a-note"])
    assert any("in the first hand-over of a round" in line for line in check(later, frozen=frozen, notes=["t01-n2"]))
