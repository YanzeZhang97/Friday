"""The second version of the harness of a learning cycle (framework 0.33.0): its rules and texts, without a run root.

The user's instructions of 2026-11-29 (PROJECT.md D82): the Proposer chooses what to investigate after a success; the
Curator is given the development history, may hand over an explicitly untested candidate, and has the same frozen
candidate connected to two task copies; a role may ask whether a run met one of two public principles and is answered
*met*, *violated* or *undetermined*. The steps of the driver on a run root are exercised by the CPU acceptance on the
host (docs/agents/agent-b.md B-0132); here are the fixed rules and the texts.

The tasks, the runs, the skills and the instructions of these tests are made up.
"""

from __future__ import annotations

import json

import pytest

from friday_agent import adapter_record, history, learning_cycle, quality_feedback, quality_principles, transfer_round
from friday_agent.learning_cycle import Operations

OPERATIONS = Operations(starts=("s1", "s2"), movable=("cup",), references=("cup", "tray"))
LIMITS = {"step_budget": 0, "settle_steps": 0, "wall_clock_s": 0.0}
ASKING = quality_feedback.request_text(runs="<runs>", next_runs="<next>", limit=3)


# ----------------------------------------------------------------------------- the two principles
def test_version_2_is_two_numbered_principles_and_version_1_is_what_it_was():
    assert quality_principles.VERSION == 1 and quality_principles.record()["sha256"] == "9a83783d9b18c0fc541822cc1d3edfd6c3ad8d99fcab13d55ac8f01481f08fef"
    second = quality_principles.record(2)
    assert second["version"] == 2 and len(second["lines"]) == 2
    told = quality_principles.block((), 2)
    # the user's sentences of the instruction that started the pilot (2026-11-29 19:36 CST), word for word
    assert told == (
        "> 1. The target object or mechanism should reach and maintain the state required by the goal. For placement, the robot should release the object and leave it stably supported at the intended destination.\n"
        "> 2. Throughout execution, the robot should maintain control of what it handles and protect surrounding objects. Purposeful contact and relocation are allowed. "
        "An uncontrolled drop, tip, or harmful collision counts as a quality failure even if the task eventually succeeds."
    )
    assert second["sha256"] == "345e30a5b75519c15b7726fff1c13a4c3a1aee519a0ec75dd8a1098918137a22"
    # the lines version 2 was first drafted with (told to no session) are kept, so that the digest the first CPU acceptance recorded can be checked
    import hashlib
    import json
    assert hashlib.sha256(json.dumps(list(quality_principles.PRINCIPLES_2_AS_FIRST_DRAFTED), ensure_ascii=False).encode("utf-8")).hexdigest().startswith("3eba3152162f")
    # a preference of a task is told after the two lines, as before
    assert quality_principles.block(("The bowl should end upright.",), 2).endswith("and, for this task:\n\n> The bowl should end upright.")
    assert not quality_principles.block().startswith("> 1.")
    with pytest.raises(ValueError):
        quality_principles.record(3)


def test_the_principles_of_version_2_name_no_thing_no_number_and_no_remedy():
    text = " ".join(quality_principles.lines_of(2)).lower()
    for word in ("box", "bowl", "plate", "drawer", "bottle", "degree", "second", "angle", "threshold"):
        assert word not in text, word
    assert not any(character.isdigit() for character in text)


# ----------------------------------------------------------------------------- the answer
def score(verdict="clean", second="clean", released=("cup",)):
    return {
        "evaluation_version": 8, "placed": {"thing": "cup", "ends": "upright"}, "released_upright_and_stable": list(released), "released_flat_and_stable": [], "clean": verdict == "clean", "verdict": verdict,
        "sensitivity": {"reading": "release_tip_measured_and_not_scored", "clean": second == "clean", "verdict": second},
    }


def test_an_answer_is_a_mapping_of_the_evaluation_the_host_holds():
    told = quality_feedback.readings(score(), goal_at_end=True, moved="cup")
    assert told == {"primary": {1: "met", 2: "met"}, "sensitivity": {1: "met", 2: "met"}}
    # the goal holds and the thing is still in the hand: the final state is not the one the goal requires
    assert quality_feedback.readings(score(released=()), goal_at_end=True, moved="cup")["primary"][1] == "violated"
    assert quality_feedback.readings(score(), goal_at_end=False, moved="cup")["primary"][1] == "violated"
    # an effect on a thing violates the second principle; something the evaluator could not decide is undetermined
    assert quality_feedback.readings(score("effects", "effects"), goal_at_end=True, moved="cup")["primary"] == {1: "met", 2: "violated"}
    assert quality_feedback.readings(score("unknown", "unknown"), goal_at_end=True, moved="cup")["primary"][2] == "undetermined"
    # the two registered readings can differ by the tip of the release alone: the role is told the primary one
    both = quality_feedback.readings(score("effects", "clean"), goal_at_end=True, moved="cup")
    assert both["primary"][2] == "violated" and both["sensitivity"][2] == "met" and both["sensitivity"][1] == both["primary"][1]


def test_a_task_that_places_nothing_is_answered_from_its_goal():
    plain = {"verdict": "clean", "clean": True}
    assert quality_feedback.readings(plain, goal_at_end=True, moved=None) == {"primary": {1: "met", 2: "met"}}
    assert quality_feedback.readings(plain, goal_at_end=False, moved=None)["primary"][1] == "violated"


# ----------------------------------------------------------------------------- the request
def test_a_request_names_runs_it_was_given_or_the_next_ones_and_one_principle():
    ok = {"requests": [{"runs": ["r1"], "principle": 2, "why": "whether the cup was knocked"}, {"runs": "next", "principle": 1, "why": "whether it ends released"}]}
    assert quality_feedback.request_refusals(ok, runs=["r1", "r2"], limit=3, next_allowed=True) == []
    assert quality_feedback.request_refusals(None, runs=[], limit=0, next_allowed=False) == []
    refused = quality_feedback.request_refusals(ok, runs=["r2"], limit=1, next_allowed=False)
    assert any("at most 1" in text for text in refused) and any("no run you were given" in text for text in refused) and any("not for this session" in text for text in refused)
    bad = {"requests": [{"runs": [], "principle": 3, "why": " ", "threshold": 5}]}
    refused = quality_feedback.request_refusals(bad, runs=["r1"], limit=3, next_allowed=True)
    assert any("`principle` is 1 or 2" in text for text in refused) and any("`why`" in text for text in refused) and any("`threshold` is not a field" in text for text in refused)
    assert quality_feedback.request_refusals({"requests": "all"}, runs=[], limit=3, next_allowed=True)
    assert quality_feedback.request_words(ok) == ["whether it ends released", "whether the cup was knocked"]


def test_what_a_role_is_told_of_a_request_names_no_measurement_and_leaves_the_question_to_the_role():
    assert "`met`" in ASKING and "`violated`" in ASKING and "`undetermined`" in ASKING and "not valid is not assessed" in ASKING
    assert "no measurement, no threshold and no remedy" in ASKING and quality_feedback.YOURS in ASKING
    assert '"next"' in ASKING and "At most 3 request(s)" in ASKING
    without = quality_feedback.request_text(runs="<runs>", next_runs=None, limit=3)
    assert '"next"' not in without


def test_the_answers_a_session_is_given_are_words_about_runs_and_nothing_else():
    text = quality_feedback.answers_text([{"run": "d01", "principle": 2, "answer": "violated"}, {"run": "d1", "principle": 1, "answer": "met"}])
    assert "| `d01` | 2 | violated |" in text and "| `d1` | 1 | met |" in text
    assert "No answer is on record" in quality_feedback.answers_text(())
    for word in ("degree", "threshold", "sensitivity", "second reading"):
        assert word not in text.lower()


# ----------------------------------------------------------------------------- the Proposer
def traces(**runs):
    return {name: {"skills": {"move": {"available": False, "registered": False, "selected": 1, "executed": 1, "verified": 1}}, "contradicted": bad, "completed": True} for name, bad in runs.items()}


def test_the_proposer_is_given_the_opportunity_to_review_a_success_when_nothing_else_holds():
    clean = dict(traces=traces(r1=False), runs_of_current_code=["r1"], notes=None)
    assert learning_cycle.proposer_triggers(**clean) == {}
    assert learning_cycle.proposer_triggers(**clean, review=True) == {"review_after_success": ["r1"]}
    # another trigger that holds is the one that is told; the latitude is said with every trigger
    held = learning_cycle.proposer_triggers(traces=traces(r1=True), runs_of_current_code=["r1"], notes=None, review=True)
    assert list(held) == ["contradicted_prediction"]
    # the second pass keeps its registered rule
    assert learning_cycle.proposer_triggers(**clean, review=True, second_pass=True) == {}
    assert learning_cycle.proposer_triggers(traces={}, runs_of_current_code=[], notes=None, review=True) == {"no_experience": []}


def test_a_counterexample_is_read_from_what_a_role_may_know():
    assert learning_cycle.counterexample_signs(completed=True, contradicted=False) == []
    assert learning_cycle.counterexample_signs(completed=False, contradicted=True, answers=["violated"]) == list(learning_cycle.COUNTEREXAMPLE_SIGNS)
    assert learning_cycle.counterexample_signs(completed=True, contradicted=False, answers=["met", "undetermined"]) == []


def test_the_bounds_are_told_as_offsets_from_the_things_a_place_is_given_by():
    bounds = {"s1": learning_cycle.bounds_of([[0.40, -0.30], [0.80, 0.30]], {"cup": (0.555, 0.0), "tray": (0.70, -0.101)})}
    assert bounds["s1"]["cup"] == [[-0.15, 0.24], [-0.30, 0.30]]          # cut inward to the centimetre
    assert bounds["s1"]["tray"] == [[-0.30, 0.10], [-0.19, 0.40]]
    plain, told = learning_cycle.operations_text(OPERATIONS), learning_cycle.operations_text(OPERATIONS, bounds)
    assert told.startswith(plain.rstrip("\n")) and "| `s1` | tray | -0.30 | +0.10 | -0.19 | +0.40 |" in told
    assert "`set_on`) is not held to the box" in told and "0.4" not in told.replace("+0.40", "")  # no absolute place of the host's frame


def proposer(**more):
    return learning_cycle.proposer_text(language="<instruction>", requirements=(), quality=quality_principles.block((), 2), operations=OPERATIONS, records=("r1",), covered={"r1": "<scene>"}, trials_left=2, allowance_tokens=0, **more)


def test_the_proposers_text_of_the_second_version_leaves_the_choice_with_it():
    text = proposer(trigger="review_after_success", second=True, asking=ASKING, bounds={"s1": {"cup": [[0.0, 0.1], [0.0, 0.1]]}})
    assert learning_cycle.PROPOSER_LATITUDE in text and "you are given the opportunity\nto review that success" in text.replace("opportunity ", "opportunity\n") or "review that success" in text
    assert "`unexpressed`" in text and "## Asking whether a run met a principle" in text and "`quality.md`" in text
    assert "no Actor session follows" in text and "nothing of it reaches the Actor" in text and "a run on record that the Actor has not yet been given" in text
    assert "reaches no other role" not in text
    # the choice of variation, object and skill stays open: the text gives no example of one
    for word in ("height", "obstacle", "bottle", "drawer", "widen"):
        assert word not in text.lower(), word
    first = proposer(trigger="untested_assumption")
    assert "reaches no other role" in first and "unexpressed" not in first and "Asking whether" not in first and learning_cycle.PROPOSER_LATITUDE not in first
    with pytest.raises(ValueError):
        proposer(trigger="review_after_success")
    with pytest.raises(ValueError):
        proposer(trigger="untested_assumption", asking=ASKING)


def test_a_proposal_may_say_what_it_could_not_express():
    proposal = {"decision": "stop", "question": "q", "reason": "r", "evidence": [], "explanations": ["a"], "unexpressed": [{"question": "what if a thing lies down", "limitation": "a thing is always set upright"}]}
    assert learning_cycle.proposal_refusals(proposal, operations=OPERATIONS, records=[], trials_left=1) == []
    assert "a thing is always set upright" in learning_cycle.proposal_words(proposal)
    proposal["unexpressed"] = [{"question": "q"}]
    assert learning_cycle.proposal_refusals(proposal, operations=OPERATIONS, records=[], trials_left=1) == ["`unexpressed` is a list of `{question, limitation}`, each a text that says something"]


# ----------------------------------------------------------------------------- the Actor
def test_version_5_of_the_actors_harness_tells_the_same_principles_and_the_same_request():
    record = transfer_round.actor_harness(5)
    assert record["quality_principles"] == quality_principles.record(2) and record["quality_feedback"]["answers"] == ["met", "violated", "undetermined"]
    assert transfer_round.actor_harness(4)["quality_principles"] == quality_principles.record(1)
    values = {"language": "<instruction>", "limits": LIMITS, "runs": 0, "allowance_tokens": 0, "repair_sessions": 0}
    fourth = transfer_round.second_text(looks={"d1": ("f",)}, earlier_runs=("d1",), development=True, expectations=True, pairs=True, principles=1, **values)
    fifth = transfer_round.second_text(looks={"d1": ("f",)}, earlier_runs=("d1",), development=True, expectations=True, pairs=True, principles=2, asking=ASKING, fifth=True, **values)
    assert "> 1. The target object or mechanism" in fifth and "> 1. The target object or mechanism" not in fourth
    assert "is the\nstart that run began from" in fifth and "Nothing was run from these starts" in fourth and "Nothing was run from these starts" not in fifth
    assert '"evidence"' in fifth and '"predicts"' in fifth and '"predicts"' not in fourth
    assert "`quality.md`" in fifth and "You are not told how a run was judged" in fourth and "You are not told how a run was judged" not in fifth
    adapted = transfer_round.second_text(looks={"d1": ("f",)}, earlier_runs=("d1",), development=True, adaptation="<asked>", principles=2, asking=ASKING, fifth=True, **values)
    assert "What you hand over is a copy of the part of this task. The part that runs now stays as it is" in adapted and "the host records what your copy changes" in adapted.replace("The host", "the host")


def test_a_revision_of_version_5_says_what_motivated_each_change_and_what_it_predicts():
    expectation = {"skill": "move", "what": "w", "measure": "control_steps", "direction": "fewer", "applies": "every_start"}
    plain = {"expectations": [expectation], "questions": []}
    assert learning_cycle.expectation_refusals(plain, revised_skills=["move"]) == []
    refused = learning_cycle.expectation_refusals(plain, revised_skills=["move"], said=True, runs=["d01"])
    assert any("`evidence`" in text for text in refused) and any("`predicts`" in text for text in refused)
    said = {"expectations": [{**expectation, "evidence": ["d01"], "predicts": "the cup stays where it stood"}], "questions": []}
    assert learning_cycle.expectation_refusals(said, revised_skills=["move"], said=True, runs=["d01"]) == []
    assert learning_cycle.expectation_refusals(said, revised_skills=["move"], said=True, runs=["d02"]) == ["expectation 1: `evidence` names `d01`, which is no run you were given"]


# ----------------------------------------------------------------------------- the Curator
def curator(**more):
    tasks = {"<task>": {"language": "<instruction>", "records": ["r1"], "earlier": [], "preferences": []}}
    return learning_cycle.curator_text(version="L0", package_files=("README.md",), tasks=tasks, history=(), allowance_tokens=0, quality=quality_principles.block((), 2), **{"limits": {"adaptations": 2}, **more})


def test_the_curators_text_of_the_second_version_names_the_untested_status_and_two_kinds_of_evidence():
    text = curator(trigger="local_revision_may_transfer", second=True, asking=quality_feedback.request_text(runs="<runs>", next_runs=None, limit=3))
    assert "explicitly untested candidate, a hypothesis of yours" in text and '"status": "supported"' in text and '"would_change"' in text
    assert "`history.md`" in text and "`history/proposals/`" in text and "`quality.md`" in text
    assert "for any of the tasks listed above" in text and "the same frozen candidate to a copy of the part of its task" in text
    assert "which is the program's own check" in text and "From the independent evaluator" in text
    assert "may repeat a sentence of a proposal" in text and "To conclude that a behaviour is better kept in its task is as good an outcome." in text
    first = curator(trigger="local_revision_may_transfer")
    assert "share something executable that the records support" in first and "untested" not in first and "history.md" not in first
    back = curator(trigger="verification_results", returned=("c1",), second=True)
    assert "`verification/adapters.md`" in back


def test_an_entry_says_its_status_and_what_would_change_the_curators_mind(tmp_path):
    entries = [{"skill": "lift", "change": "added", "supporting_records": ["r1"], "expected_effect": "e", "tested_limits": "none yet", "scope": "s"}]
    known = {"r1": {"skills": {"lift": {"executed": 0}}, "implementations": {}}, "r2": {"skills": {"lift": {"executed": 1}}, "implementations": {"lift": "abc"}}}
    assert learning_cycle.entry_status("lift", identity="abc", traces=known) == "supported"
    assert learning_cycle.entry_status("lift", identity="other", traces=known) == "untested" and learning_cycle.entry_status("lift", identity=None, traces=known) == "untested"
    said = [{**entries[0], "status": "supported"}]
    assert learning_cycle.status_refusals(said, candidate={"lift": "other"}, traces=known) and learning_cycle.status_refusals(said, candidate={"lift": "abc"}, traces=known) == []
    assert learning_cycle.status_refusals([{**entries[0], "status": "untested"}], candidate={"lift": "other"}, traces=known) == []


def test_what_a_hand_over_cites_is_told_apart_from_what_it_was_given():
    curation = {"summary": "the trial s9-d01-0001 shows the grasp", "entries": [{"skill": "lift", "supporting_records": ["r1"]}], "checks": [{"id": "c", "records": ["r2"], "question": "as in r3?"}]}
    cited = learning_cycle.cited_records(curation, ["r1", "r2", "r3", "r4", "s9-d01-0001", "s9-d01-00012"])
    assert cited == {"named": ["r1", "r2"], "mentioned": ["s9-d01-0001"]}    # `r3` is too short to be looked for in a text; a longer name is not a match for a shorter one


def test_what_comes_back_of_a_check_tells_the_programs_check_apart_from_the_evaluator():
    run = {"name": "c-run", "task": "t", "case": "d1", "scene": "<scene>", "version": "candidate", "valid": True, "completed": True, "contradicted": False, "part": "a copy adapted to the candidate (session 9)",
           "skill": {"selected": 1, "executed": 1, "verified": 1, "control_steps": 40, "control_steps_by_package_functions_only": 40}, "quality": {"1": "met", "2": "undetermined"},
           "skills": {"lift": {"available": True, "selected": 1, "executed": 1, "verified": 1}, "tidy": {"available": False, "selected": 1, "executed": 0, "verified": 0}}}
    invalid = {"name": "c-bad", "task": "t", "case": "d2", "scene": "<scene>", "version": "published", "valid": False, "why_not_valid": "the run was not valid and is made once more; nothing of it is read"}
    result = {"id": "c1", "skill": "lift", "route": "evaluator", "status": "run", "question": "q", "prediction": "p", "would_change": "w", "candidate": {"label": "x-c1", "snapshot_sha256": "0" * 64}, "runs": [run, invalid]}
    text = learning_cycle.verification_text([result], second=True)
    assert "verified (the program's own check)" in text and "principle 2 (the evaluator)" in text
    assert "| `c-run` | t | `d1` | <scene> | candidate | a copy adapted to the candidate (session 9) | 1 | 1 | 1 | no | yes | met | undetermined |" in text
    assert "not valid, and not assessed" in text and "skills executed: `lift` (1 of 1 verified, from the library)" in text and "of them sent by functions of the library only: 40" in text
    assert "principle 1" not in learning_cycle.verification_text([{**result, "runs": [{key: value for key, value in run.items() if key not in ("quality", "skills", "part")}]}])


def test_the_frozen_harness_of_the_second_version_is_a_record_of_its_own():
    campaign = {"experiment": {"model": "<model>", "effort": "<effort>"}}
    common = dict(campaign=campaign, operations=OPERATIONS, limits={}, criteria={}, quality=True)
    first = learning_cycle.harness_record(actor=transfer_round.actor_harness(4), **common)
    second = learning_cycle.harness_record(actor=transfer_round.actor_harness(5), second=True, requests=4, **common)
    assert "cycle_harness" not in first and "review_after_success" not in first["roles"]["proposer"]["triggers"] and first["quality_principles"]["version"] == 1
    assert second["cycle_harness"] == 2 and second["quality_principles"]["version"] == 2 and second["roles"]["proposer"]["triggers"][-1] == "review_after_success"
    assert second["quality_feedback"]["requests_at_a_hand_over"] == 4 and second["quality_feedback"]["reading_told_to_a_role"] == "primary"
    assert second["roles"]["curator"]["task_text_sha256"] != first["roles"]["curator"]["task_text_sha256"] and second["sha256"] != first["sha256"]
    with pytest.raises(ValueError):
        learning_cycle.harness_record(actor={}, campaign=campaign, operations=OPERATIONS, limits={}, criteria={}, second=True)


# ----------------------------------------------------------------------------- the development history
def test_the_history_marks_what_ran_what_was_refused_and_what_remains_unanswered():
    log = [
        {"step": "trigger", "role": "proposer", "session": "0002", "trigger": "review_after_success"},
        {"step": "proposal_accepted", "chosen_by": "proposer:0002", "decision": "trial", "question": "does it hold from a moved start?", "trials": {"mine-a": "d01", "mine-b": "d02"}, "kinds": {"d01": "case", "d02": "control"}, "for_check": None},
        {"step": "trial_refused", "chosen_by": "host", "session": "0002", "trial": "mine-c", "refusals": ["the cup is set outside the part of the table the task uses"]},
        {"step": "run_not_valid", "chosen_by": "host", "run": "x-d02-0001", "kind": "trial", "attempt": 1},
        {"step": "trial_run", "chosen_by": "proposer:0002", "trial": "mine-a", "handed_on_as": "d01", "run": "x-d01-0001", "kind": "case"},
        {"step": "counterexample", "chosen_by": "rule", "proposer": "0002", "signs": ["a_step_ended_otherwise_than_predicted"]},
        {"step": "actor_hand_over", "chosen_by": "actor:0003", "changed": ["program.py"], "declaration_changed": ["move"]},
        {"step": "revision_recorded", "chosen_by": "actor:0003", "session": "0003", "changes": [{"skill": "move", "what": "a wider approach", "evidence": ["d01"], "predicts": "the step ends as predicted"}]},
        {"step": "expectations_read", "chosen_by": "rule", "results": [{"skill": "move", "measure": "control_steps", "direction": "more", "applies": "every_start", "status": "as_expected"}]},
        {"step": "candidate", "chosen_by": "curator:0004", "decision": "template", "summary": "one approach for two tasks", "package": "x-c1", "entries": [{"skill": "approach", "change": "added"}], "adaptations": ["t", "u"], "checks": ["c1", "c2"]},
        {"step": "entry_status", "chosen_by": "host", "package": "x-c1", "skill": "approach", "status": "untested"},
        {"step": "check_routed", "chosen_by": "rule", "check": "c1", "status": "to_run"},
        {"step": "adaptation_hand_over", "chosen_by": "actor:0005", "package": "x-c1", "task": "u", "changed": ["program.py"], "declaration_changed": ["approach"]},
        {"step": "check_run", "chosen_by": "curator:0004", "check": "c1", "run": "x-c1-u-d1-c"},
        {"step": "check_unresolved", "chosen_by": "rule", "check": "c2", "why": "no session of the Proposer is left"},
        {"step": "verdict", "chosen_by": "curator:0006", "check": "c1", "decision": "retain", "why": "it ran in both"},
        {"step": "candidate_settled", "chosen_by": "host", "candidate": "x-c1", "decision": "keep_as_candidate", "version": None},
    ]
    runs = {
        "x-d01-0001": {"task": "t", "session": "0001", "package": "lab", "case": "d01", "handed_case": "d01", "scene": "<moved>", "kind": "trial", "valid": True},
        "x-d02-0001": {"task": "t", "session": "0001", "package": "lab", "case": "d02", "scene": "<far>", "kind": "trial", "valid": False},
        "x-pub-t-d1-c": {"task": "t", "session": "0001", "package": "x-c1", "case": "d1", "scene": "<plain>", "kind": "publication", "valid": True},
    }
    cycle = {"tag": "x", "task": "t", "log": log, "runs": runs, "trials": {"d01": {"words": "<moved>"}}, "proposals": {"0002": {"unexpressed": [{"question": "a lying thing?", "limitation": "always upright"}], "reason": "r"}},
             "curations": {"0004": {"entries": [{"skill": "approach", "status": "untested", "expected_effect": "the hand ends over the thing", "scope": "upright things"}], "checks": [{"id": "c1", "skill": "approach", "route": "evaluator", "question": "does it run in u?"}]}},
             "questions": {"0003": [{"question": "was the cup touched?", "would_change": "the approach"}]}}
    told = history.collect([cycle], facts={"x-d01-0001": {"completed": True, "contradicted": True}}, answers={"x-d01-0001": {"2": "met"}}, versions={"lab": "L0"}, parts={"t": ["0001", "0003"], "u": ["0009"]})
    assert "x-pub-t-d1-c" not in told["runs"]                        # a run of the host's own decision on a candidate is no part of the history
    assert told["runs"]["x-d01-0001"]["library"] == "L0" and told["runs"]["x-d01-0001"]["trial_kind"] == "case" and not told["runs"]["x-d02-0001"]["valid"]
    text = history.text(told, tasks={"t": "<instruction t>", "u": "<instruction u>"})
    assert "Trial `d01` (case), <moved>: run as `x-d01-0001`." in text and "Trial `d02` (control): not run." in text and "refused by the host: the cup is set outside" in text
    assert "a counterexample: a_step_ended_otherwise_than_predicted" in text and "A question it could not express: a lying thing?" in text
    assert "principle 2: met" in text and "| not valid | - | not assessed |" in text
    assert "It said of `move`: a wider approach Motivated by: d01. It predicted: the step ends as predicted" in text and "the matched runs: `as_expected`" in text
    assert "Entry `approach` (added, untested): expected effect: the hand ends over the thing" in text and "The part of `u` was adapted to it in a copy (session 0005)" in text
    assert "Verdict: retain: it ran in both" in text and "The host's decision: keep_as_candidate." in text
    left = "\n".join(text.split("## What remains unanswered")[1:])
    assert "check `c2`" in left and "could not express" in left and "refused by the host" in left and "run `x-d02-0001` was not valid" in left
    assert "session 0001 then session 0003" in text and "The Actor, session 0003" in text
    json.dumps(told)


# ----------------------------------------------------------------------------- what a copy of a part changed
def test_the_changes_of_a_program_are_told_function_by_function():
    before = "# a part\nA = 1\n\ndef keep(x):\n    return x\n\ndef old(x):\n    return x + A\n\ndef turn(x):\n    return -x\n"
    after = "A = 1\n\ndef keep(x):\n    return x\n\n\ndef turn(x):\n    # the other way\n    return x\n\ndef hook(x):\n    return A\n"
    told = adapter_record.program_changes(before, after)
    assert told["removed"] == ["old"] and told["added"] == ["hook"] and told["changed"] == ["turn"]
    assert (told["functions_before"], told["functions_after"]) == (3, 3) and (told["code_lines_before"], told["code_lines_after"]) == (7, 7)
    assert adapter_record.program_changes(before, before + "\n# a comment\n")["changed"] == []


# ----------------------------------------------------------------------------- the allocation of the independent round
def rule_state(**more):
    state = {
        "sessions_left": {"proposer": 2, "actor": 3, "curator": 3}, "trials_left": 2, "passes_left": 1, "tokens_left": 3_000_000, "reserve_tokens": 0, "unseen_runs": [],
        "estimates": {"proposer": 250_000, "actor": 450_000, "curator": 600_000, "curator_return": 400_000}, "later": {"pass_proposer": 1_900_000, "pass_actor": 1_450_000, "adaptation": 400_000, "request": 400_000},
        "proposer_triggers": {"review_after_success": ["r1"]}, "curator_triggers": {"local_revision_may_transfer": ["t"]},
    }
    return {**state, **more}


def test_the_independent_round_spends_from_its_ring_and_the_curators_loop_leaves_the_ring_untouched():
    assert learning_cycle.next_step(rule_state(ring_fence_left=900_000))["role"] == "proposer"
    # what is left of the ring does not hold the Proposer's estimate: the pass is not opened, and the Curator comes
    assert learning_cycle.next_step(rule_state(ring_fence_left=200_000))["role"] == "curator"
    # the Actor is handed a counterexample within the ring
    assert learning_cycle.next_step(rule_state(ring_fence_left=500_000, unseen_runs=["x"]))["role"] == "actor"
    blocked = learning_cycle.next_step(rule_state(ring_fence_left=400_000, unseen_runs=["x"], proposer_triggers={}, curator_triggers={}))
    assert blocked["step"] == "stop" and "no Actor session left or affordable" in blocked["why"][0]
    # the Curator's loop: an adaptation is opened only when it leaves the ring and the return of its result
    waiting = {"adaptations": ["t", "u"], "to_run": [], "to_design": [], "unreturned": []}
    assert learning_cycle.next_step(rule_state(verification=waiting, adaptations_left=2, tokens_left=1_700_000, ring_fence_left=900_000))["step"] == "adaptation_not_made"
    opened = learning_cycle.next_step(rule_state(verification=waiting, adaptations_left=2, tokens_left=1_700_000, ring_fence_left=0))
    assert opened["role"] == "actor" and opened["tasks"] == ["t", "u"]
    # without a ring the rule is what it was
    assert learning_cycle.next_step(rule_state())["role"] == "proposer" and learning_cycle.next_step(rule_state(tokens_left=2_000_000))["role"] == "curator"


# ----------------------------------------------------------------------------- framework 0.33.1: what the instruction that started the pilot changed
def test_the_ring_is_kept_while_the_independent_round_is_open_and_no_longer():
    from friday_agent.cycle_core import Core

    told = {"proposer_triggers": {}, "proposer_stopped": False, "trials_left": 1, "passes_left": 0, "unseen_runs": []}
    assert Core.round_over({}, told)
    # a pass the fixed rule can still open, a run that is due, a run the Actor has not been handed, an open session of the round
    assert not Core.round_over({}, {**told, "proposer_triggers": {"review_after_success": ["r"]}, "passes_left": 1})
    assert Core.round_over({}, {**told, "proposer_triggers": {"review_after_success": ["r"]}, "passes_left": 1, "proposer_stopped": True})
    assert not Core.round_over({"to_run": [{"name": "x"}]}, told)
    assert not Core.round_over({}, {**told, "unseen_runs": ["x"]})
    assert not Core.round_over({"open_session": {"role": "actor", "trigger": "new_development_evidence"}}, told)
    # a session of the Curator's loop keeps nothing open
    assert Core.round_over({"open_session": {"role": "actor", "trigger": "adaptation_to_a_candidate"}}, told)
    assert Core.round_over({"open_session": {"role": "proposer", "trigger": "curator_request"}}, told)


def test_the_curators_first_session_and_an_adaptation_leave_the_return_of_the_final_results():
    over = {"proposer_triggers": {}, "passes_left": 0}
    # with what the registration leaves for a return, the Curator's first session is opened only when a return fits after it
    later = {"pass_proposer": 0, "pass_actor": 0, "adaptation": 400_000, "request": 400_000, "curator": 400_000}
    assert learning_cycle.next_step(rule_state(**over, later=later, tokens_left=1_000_000))["role"] == "curator"
    short = learning_cycle.next_step(rule_state(**over, later=later, tokens_left=999_999))
    assert short["step"] == "stop" and "no Curator session left or affordable" in short["why"][0]
    # a registration that names nothing for it opens the session as before
    assert learning_cycle.next_step(rule_state(**over, tokens_left=600_000))["role"] == "curator"
    # the first of two adaptations leaves the second and the return (the host adds the second to `adaptation`)
    waiting = {"adaptations": ["t", "u"], "to_run": [], "to_design": [], "unreturned": []}
    first = {**later, "adaptation": 850_000}
    assert learning_cycle.next_step(rule_state(**over, later=first, verification=waiting, adaptations_left=2, tokens_left=1_300_000))["role"] == "actor"
    assert learning_cycle.next_step(rule_state(**over, later=first, verification=waiting, adaptations_left=2, tokens_left=1_299_999))["step"] == "adaptation_not_made"


def test_the_curator_is_told_that_a_candidate_changed_after_the_adaptations_awaits_validation():
    back = curator(trigger="verification_results", second=True, returned=("c1",), limits={"adaptations": 0, "revised_candidate": "awaits_validation"})
    assert "the host records that version as awaiting validation, runs none of it and adapts no part" in back
    plain = curator(trigger="verification_results", second=True, returned=("c1",))
    assert "awaiting validation" not in plain


def test_the_history_tells_what_was_proposed_apart_from_what_the_runs_established():
    from friday_agent import history

    log = [
        {"step": "trigger", "role": "proposer", "session": "0002", "trigger": "review_after_success"},
        {"step": "proposal_accepted", "chosen_by": "proposer:0002", "decision": "stop", "question": "is the approach too close?", "reason": "no trial would tell", "for_check": None},
        {"step": "counterexample", "chosen_by": "rule", "proposer": "0002", "signs": ["a_step_ended_otherwise_than_predicted"], "in_the_trials": {}, "in_the_runs_the_actor_was_not_given": {"x-d1": ["a_step_ended_otherwise_than_predicted"]}},
        {"step": "candidate", "chosen_by": "curator:0004", "decision": "template", "summary": "s", "package": "x-c2", "entries": [], "adaptations": [], "checks": []},
        {"step": "candidate_awaiting_validation", "chosen_by": "rule", "package": "x-c2", "revises": "x-c1"},
    ]
    found = history.collect([{"tag": "x", "task": "t", "log": log, "proposals": {"0002": {"question": "is the approach too close?"}}}], facts={}, answers={}, versions={}, parts={})
    told = history.text(found, tasks={"t": "<instruction>"})
    assert "What a session asked, explained or predicted is what it proposed." in told
    assert "- Proposed by the session, its question: is the approach too close?" in told
    assert "- What the runs established (the host's rule): a counterexample: a_step_ended_otherwise_than_predicted (in a run on record the Actor had not been given); the Actor was given the runs." in told
    assert "- The host's decision: awaiting validation: it revises `x-c1` after the parts were adapted to that one, and no run has executed it." in told


def test_the_curator_says_for_each_task_what_the_candidate_is_expected_to_do_there_before_anything_is_run():
    text = curator(trigger="local_revision_may_transfer", second=True)
    assert '`{"task": name, "what": text, "expected_effect": text}`' in text and "is put on record before anything is run and is not given to" in text
    assert '`{"task": name, "what": text}`, empty when no part has to change.' in curator(trigger="local_revision_may_transfer")
    from friday_agent import history

    log = [{"step": "candidate", "chosen_by": "curator:0004", "decision": "template", "summary": "s", "package": "x-c1", "entries": [], "adaptations": ["t"], "checks": [], "expected_by_task": {"t": "the planner selects `approach` where a cup is in the way"}}]
    told = history.text(history.collect([{"tag": "x", "task": "t", "log": log}], facts={}, answers={}, versions={}, parts={}), tasks={"t": "<instruction>"})
    assert "- Expected of it in `t`, said before any run: the planner selects `approach` where a cup is in the way" in told


# ----------------------------------------------------------------------------- framework 0.33.2: answers about quality that a hand-over left undelivered
def test_answers_the_curator_asked_for_come_back_with_the_checks_or_by_themselves():
    asking = quality_feedback.request_text(runs="<runs>", next_runs=None, limit=3)
    with_checks = curator(trigger="verification_results", second=True, returned=("c1",), answers_back=30, asking=asking)
    assert "The 30 answer(s) are in `quality.md`, each with\nits run and its principle" in with_checks and "Say so for every check that came back (`verdicts`)" in with_checks
    # an answer is about a whole run, in the user's words; what it means for a claim is left to the session
    assert 'An answer is about a whole run. In the user\'s\nwords: "A run-level violation alone does not identify which skill caused it."' in with_checks
    assert "What an answer means for a claim of yours is yours to work out from the public records." in with_checks
    alone = curator(trigger="verification_results", second=True, answers_back=2, asking=asking)
    assert "## What came back" in alone and "The 2 answer(s) are in `quality.md`" in alone and "the candidate you handed over last" in alone and "`verification/index.md` says" not in alone
    # nothing of the kind without answers, and none in the first version of the harness
    assert "answer(s) are in `quality.md`" not in curator(trigger="verification_results", second=True, returned=("c1",))
    with pytest.raises(ValueError):
        curator(trigger="verification_results", second=True)
    with pytest.raises(ValueError):
        curator(trigger="verification_results", returned=("c1",), answers_back=2)


def test_undelivered_answers_open_a_return_whatever_they_say_and_keep_the_loop_open_until_then():
    from friday_agent.cycle_core import Core

    over = {"proposer_triggers": {}, "passes_left": 0, "curator_triggers": {}}
    waiting = {"adaptations": [], "to_run": [], "to_design": [], "unreturned": [], "answers": 3}
    step = learning_cycle.next_step(rule_state(**over, verification=waiting))
    assert step == {"step": "session", "role": "curator", "trigger": "verification_results", "records": [], "checks": []}
    # with checks that were answered at once, they are returned with the answers
    assert learning_cycle.next_step(rule_state(**over, verification={**waiting, "unreturned": ["c1"]}))["checks"] == ["c1"]
    # no session of the Curator left or affordable: the answers are not returned, and the rule says so
    assert learning_cycle.next_step(rule_state(**over, verification=waiting, tokens_left=399_999))["step"] == "results_not_returned"
    # the loop is not closed while answers wait, and is closed when nothing waits
    state = {"verification": dict(waiting)}
    Core.close_verification_if_done(state)
    assert state["verification"] == waiting and not state.get("candidate_awaiting_checks")
    state = {"verification": {**waiting, "answers": 0}}
    Core.close_verification_if_done(state)
    assert state["verification"] is None and state["candidate_awaiting_checks"]
    assert {"answers_to_return", "answers_returned"} <= set(learning_cycle.STEPS)
