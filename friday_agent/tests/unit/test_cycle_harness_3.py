"""The third version of the cycle's harness (framework 0.37.0, ``cycle_harness: 3``).

The user's instruction of 2026-12-01 (PROJECT.md D89): "Give the Proposer and Curator clearer mandates." What each role
is asked of the records, the whole public record of each run as files a session can read, the host's record of what a
session opened, and the runs that challenge a shared skill laid out by a fixed rule.
"""

from __future__ import annotations

import json

import pytest
from test_cycle_harness_2 import curator, proposer

from friday_agent import cycle_three, learning_cycle, quality_feedback, transfer_round

# Words of a researcher's reading of one cycle that no text of the harness may hold: it names no thing, task or skill.
NOT_TOLD = ("bowl", "bottle", "drawer", "plate", "cream", "grasp is lost", "held", "relocate", "top_drawer")


# ----------------------------------------------------------------------------------------------------------------- the texts
def test_the_proposer_is_asked_which_claim_is_least_well_tested_and_keeps_the_choice_of_means():
    second = proposer(trigger="review_after_success", second=True, asking=quality_feedback.request_text(runs="<runs>", next_runs="<next>", limit=6))
    text = cycle_three.proposer_text(second)

    assert "is\nleast well tested and worth investigating" in text
    for phrase in ("the phases of the task", "the roles of the things in the scene", "the spatial relations between them", "events that a completed episode could conceal"):
        assert phrase in text, phrase
    assert "Several different starts may exercise essentially the same situation" in text
    assert "The registered evaluator decides how a run is scored" in text and "you do not set a criterion of your own" in text
    assert "a record you already have; a question to the evaluator about runs\non record; a new trial; a control for a trial; or stopping with reasons" in text
    assert "- `trajectories/`: the whole public record of each run on record" in text and "`episode/steps.csv` has one row for each control" in text
    for field in ("## The claims behind your proposal", "`/work/out/proposal.json` also carries:", "- `claims`:", "- `chosen`:", "- `means`:"):
        assert field in text, field
    # Everything the second version told is still told, in its order.
    assert text.replace(cycle_three.PROPOSER_SECTION, "").replace(cycle_three.PROPOSER_GIVEN + cycle_three.SENDING_GIVEN, "").replace(cycle_three.PROPOSER_FIELDS.lstrip("\n") + "\n", "") == second.replace(cycle_three.REVIEW_OLD, cycle_three.REVIEW_FIRST)
    assert text.index("## What the runs on record have and have not tested") < text.index("## What you are given") < text.index("- `claims`:") < text.index("## How your proposal is used")
    for word in NOT_TOLD:
        assert word not in cycle_three.PROPOSER_SECTION + cycle_three.PROPOSER_FIELDS, word


def test_the_curator_is_asked_to_compare_two_tasks_in_their_code_and_in_stretches_of_their_runs():
    second = curator(trigger="local_revision_may_transfer", second=True)
    text = cycle_three.curator_text(second)

    assert "select two that you judge related and compare them\nwhere it counts" in text
    assert "a reusable check, an executable action, or an operation of\nseveral stages" in text and "it is an illustration of scale and not a suggestion" in text
    for phrase in ("which behaviour can carry across objects or across goals", "which choices a shared implementation can make by itself", "which requirements the caller, the part of a task, has to supply"):
        assert phrase in text, phrase
    assert "what state it returns to its caller when it succeeded, when it failed, and when it cannot tell which" in text
    assert "say what difference in the records supports that" in text and "is no\nsuch difference" in text
    # The user's instruction of 2026-12-01 10:50 CST (PROJECT.md D90): a smaller thing than a skill is a result, a divergence
    # may be met by one implementation that observes, and the records may not settle it.
    assert "A shared precondition, a shared prediction of an effect, or a shared function that checks one is a\nworthwhile result in its own right; a complete shared skill is as welcome" in text
    assert "whether something that could be observed at the time would let one shared\n  implementation choose appropriately in both" in text
    assert "How far the evidence supports reuse is yours to say" in text
    assert "a divergence observed, its cause undetermined" in text and "insufficient evidence to share" in text and "neither asks\nyou for a cause or a difference the records do not show" in text
    assert '"finding":\n  one of [\'shared\', \'kept_local\', \'cause_undetermined\', \'insufficient_evidence\']' in text and "`\"ground\"`, one of ['difference', 'cause_undetermined', 'insufficient_evidence']" in text
    assert "from the shared implementation, from what the part of a task binds it to, from\na limit of where the skill applies, or from a later action" in text
    assert "where they do, the records decide" in text
    assert "- `tasks/<name>/trajectories/`" in text and "- `challenges.md`:" in text and "- `comparison` (when at least two tasks have runs on record)" in text and "`/work/out/curation.json` also carries:" in text
    assert text.index("## Comparing two tasks") < text.index("## When a run challenges a shared skill") < text.index("## What you may decide") < text.index("- `comparison`") < text.index("## How your proposal is used")
    alone = cycle_three.curator_text(second, comparing=False)
    assert "- `comparison` (left out here: fewer than two tasks have runs on record)" in alone
    for word in NOT_TOLD:
        assert word not in cycle_three.CURATOR_SECTION + cycle_three.CURATOR_FIELDS + cycle_three.CURATOR_GIVEN, word


def test_a_candidate_revised_after_its_checks_is_frozen_apart_and_run_again_and_the_curator_is_told_so():
    back = curator(trigger="verification_results", second=True, returned=("c1",), limits={"adaptations": 0, "revised_candidate": "awaits_validation"})
    text = cycle_three.curator_text(back)

    assert "awaiting validation" not in text
    assert "what you hand over is frozen as a candidate of its own" in text and "that candidate was tested as you wrote it" in text
    assert "the ones that went otherwise than you predicted and the ones that passed" in text and "No part is adapted again in this cycle" in text


def test_version_6_of_the_actors_harness_asks_which_observation_changed_a_decision():
    fifth, sixth = transfer_round.actor_harness(5), transfer_round.actor_harness(6)

    assert sixth["new_task_text_sha256"] == fifth["new_task_text_sha256"]  # a first preparation is told what it was
    assert sixth["revision_text_sha256"] != fifth["revision_text_sha256"] and sixth["quality_principles"] == fifth["quality_principles"]
    common = transfer_round.second_text(
        language="<instruction>", limits={"step_budget": 0, "settle_steps": 0, "wall_clock_s": 0.0}, looks={"<look>": ("<file>",)}, earlier_runs=("<run>",), runs=0, allowance_tokens=0,
        repair_sessions=0, development=True, expectations=True, pairs=True, principles=2, preferences=(), asking="<asking>", fifth=True,
    )
    text = transfer_round.sixth_text(common)
    assert "- `decisions`: which observation changed a decision of yours" in text and '"uncertain": what\n  remains uncertain about it' in text
    assert "- `trajectories/`: the whole public record of each run of `evidence/`" in text and "Which stretch of which run to open is yours to choose." in text
    assert text.replace(cycle_three.actor_given("evidence"), "").replace(cycle_three.ACTOR_FIELDS, "") == common
    with pytest.raises(ValueError, match="has changed"):
        cycle_three.actor_expectations("a text without the section")


# ------------------------------------------------------------------------------------------------------------ the hand-overs
def proposal(**changes):
    claim = {"claim": "c", "about": "quality", "phase": "p", "exercised_by": ["r1"], "situations": "one", "could_conceal": "nothing"}
    told = {"decision": "trial", "claims": [claim, {**claim, "about": "generalization", "exercised_by": []}], "chosen": 2, "means": "trial", "trials": [{"name": "t", "kind": "case"}]}
    return {**told, **changes}


def test_a_proposal_names_the_claims_it_weighed_the_one_it_chose_and_its_means():
    records = {"r1": 100, "r2": None}

    assert cycle_three.claims_refusals(proposal(), records=records, requested=False) == []
    assert cycle_three.claims_refusals(proposal(claims=[proposal()["claims"][0]]), records=records, requested=False) == ["`claims`: at least two claims you weighed, each an object"]
    assert any("`chosen`" in line for line in cycle_three.claims_refusals(proposal(chosen=3), records=records, requested=False))
    assert any("names runs on record" in line for line in cycle_three.claims_refusals(proposal(claims=[{**proposal()["claims"][0], "exercised_by": ["r9"]}, proposal()["claims"][1]]), records=records, requested=False))
    # The means and the decision agree: a trial is proposed, anything else stops.
    assert any("is proposed with the decision `trial`" in line for line in cycle_three.claims_refusals(proposal(means="stop"), records=records, requested=False))
    assert any("holds no trial of that kind" in line for line in cycle_three.claims_refusals(proposal(means="control"), records=records, requested=False))
    assert cycle_three.claims_refusals(proposal(decision="stop", means="stop", trials=[]), records=records, requested=False) == []
    assert any("none was handed over" in line for line in cycle_three.claims_refusals(proposal(decision="stop", means="evaluator_query"), records=records, requested=False))
    assert cycle_three.claims_refusals(proposal(decision="stop", means="evaluator_query"), records=records, requested=True) == []
    # A record that already answers is named with the stretch that shows it.
    answered = proposal(decision="stop", means="existing_record", answer={"run": "r1", "from_step": 10, "to_step": 40, "shows": "s"})
    assert cycle_three.claims_refusals(answered, records=records, requested=False) == []
    assert any("has 100 control steps" in line for line in cycle_three.claims_refusals({**answered, "answer": {**answered["answer"], "to_step": 140}}, records=records, requested=False))
    assert any("is not a run you were given" in line for line in cycle_three.claims_refusals({**answered, "answer": {**answered["answer"], "run": "r9"}}, records=records, requested=False))


def test_an_actor_says_which_observation_changed_a_decision_and_where_the_records_show_it():
    runs, files = {"d01": 300}, ["evidence/index.md"]
    said = {"observation": "o", "run": "d01", "from_step": 20, "to_step": 60, "decision": "d", "uncertain": "nothing"}

    assert cycle_three.decisions_refusals({"decisions": [said]}, runs=runs, files=files, changed=True) == []
    assert cycle_three.decisions_refusals({"decisions": []}, runs=runs, files=files, changed=False) == []
    assert cycle_three.decisions_refusals({"decisions": []}, runs=runs, files=files, changed=True) == ["`decisions`: you changed the code; say which observation changed a decision, at least one"]
    assert cycle_three.decisions_refusals({}, runs=runs, files=files, changed=False) == ["`decisions`: a list (empty only when you leave the code as it is)"]
    assert any("`uncertain` is a text" in line for line in cycle_three.decisions_refusals({"decisions": [{**said, "uncertain": ""}]}, runs=runs, files=files, changed=True))
    assert any("the first not after the second" in line for line in cycle_three.decisions_refusals({"decisions": [{**said, "from_step": 80}]}, runs=runs, files=files, changed=True))
    by_file = {key: value for key, value in said.items() if key not in ("run", "from_step", "to_step")}
    assert cycle_three.decisions_refusals({"decisions": [{**by_file, "file": "evidence/index.md"}]}, runs=runs, files=files, changed=True) == []
    assert any("is not a file you were given" in line for line in cycle_three.decisions_refusals({"decisions": [{**by_file, "file": "notes.md"}]}, runs=runs, files=files, changed=True))


TASKS = {
    "a": {"files": {"tasks/a/part/program.py", "part/program.py"}, "runs": {"a1": 200}},
    "b": {"files": {"tasks/b/part/program.py", "part/program.py"}, "runs": {"b1": 300}},
    "c": {"files": set(), "runs": {}},
}


def comparison(**changes):
    told = {
        "tasks": ["a", "b"], "behaviour": "x", "carries_across": "y", "from_observation": "z", "caller_supplies": "w", "differences": "v", "finding": "kept_local",
        "code": [{"task": "a", "file": "tasks/a/part/program.py", "functions": ["f"]}, {"task": "b", "file": "part/program.py", "functions": ["g"]}],
        "intervals": [{"task": "a", "run": "a1", "from_step": 10, "to_step": 50, "shows": "s"}, {"task": "b", "run": "b1", "from_step": 0, "to_step": 300, "shows": "t"}],
    }
    return {**told, **changes}


def test_a_curator_compares_the_own_code_and_stretches_of_runs_of_two_tasks():
    assert cycle_three.comparison_refusals({"comparison": comparison()}, tasks=TASKS) == []
    assert cycle_three.comparison_refusals({}, tasks=TASKS) == ["`comparison`: at least two tasks have runs on record; select two and compare their own code and stretches of their runs"]
    # With one task that has runs there is nothing to compare, and nothing is asked.
    assert cycle_three.comparison_refusals({}, tasks={"a": TASKS["a"], "c": TASKS["c"]}) == []
    assert any("two different tasks with runs on record" in line for line in cycle_three.comparison_refusals({"comparison": comparison(tasks=["a", "c"])}, tasks=TASKS))
    one_sided = comparison(code=[comparison()["code"][0]], intervals=[comparison()["intervals"][0]])
    found = cycle_three.comparison_refusals({"comparison": one_sided}, tasks=TASKS)
    assert any("names no code of `b`" in line for line in found) and any("names no stretch of a run of `b`" in line for line in found)
    assert any("is not a file below `tasks/a/`" in line for line in cycle_three.comparison_refusals({"comparison": comparison(code=[{"task": "a", "file": "tasks/b/part/program.py", "functions": ["f"]}, comparison()["code"][1]])}, tasks=TASKS))
    assert any("has 200 control steps" in line for line in cycle_three.comparison_refusals({"comparison": comparison(intervals=[{"task": "a", "run": "a1", "from_step": 10, "to_step": 500, "shows": "s"}, comparison()["intervals"][1]])}, tasks=TASKS))


def test_a_run_that_came_back_with_the_results_of_a_check_is_a_run_of_its_task_the_curator_was_given():
    # Framework 0.37.1 (the return of round 32): the runs below `verification/` count with those below `tasks/`.
    results = [
        {"id": "k1", "runs": [{"name": "back-b", "task": "b", "valid": True}, {"name": "back-other", "task": "z", "valid": True}, {"name": "not-returned", "task": "a", "valid": True}]},
        {"id": "k2", "route": "existing_evidence"},
    ]
    runs = cycle_three.runs_given({"a": {"a1": "/p/a1"}, "b": {"b1": "/p/b1"}, "c": {}}, results, returned=["back-b", "back-other"], last={"a1": 200, "b1": 300, "back-b": 120})
    assert runs == {"a": {"a1": 200}, "b": {"b1": 300, "back-b": 120}, "c": {}}
    tasks = {name: {"files": TASKS[name]["files"], "runs": runs[name]} for name in TASKS}
    cited = comparison(intervals=[comparison()["intervals"][0], {"task": "b", "run": "back-b", "from_step": 5, "to_step": 120, "shows": "t"}])
    assert cycle_three.comparison_refusals({"comparison": cited}, tasks=tasks) == []
    # As before: a run that was not given, a stretch past the run's end, and a returned run named under another task.
    assert cycle_three.comparison_refusals({"comparison": cited}, tasks=TASKS) == ["`comparison.intervals` 2: `back-b` is not a run you were given"]
    past = comparison(intervals=[comparison()["intervals"][0], {"task": "b", "run": "back-b", "from_step": 5, "to_step": 121, "shows": "t"}])
    assert cycle_three.comparison_refusals({"comparison": past}, tasks=tasks) == ["`comparison.intervals` 2: `back-b` has 120 control steps; a stretch ends within them"]
    other = comparison(intervals=[{"task": "a", "run": "back-b", "from_step": 5, "to_step": 120, "shows": "s"}, comparison()["intervals"][1]])
    assert cycle_three.comparison_refusals({"comparison": other}, tasks=tasks) == ["`comparison.intervals` 1: `back-b` is not a run you were given"]
    assert cycle_three.runs_given({"a": {"a1": "/p/a1"}}, [], returned=[], last={}) == {"a": {"a1": None}}


def test_an_added_entry_says_what_it_is_and_what_it_returns_and_a_local_one_what_difference_keeps_it_local():
    base = {"comparison": comparison()}
    entry = {"skill": "s", "change": "added", "kind": "check", "returns": {"success": "a", "failure": "b", "uncertain": "c"}}

    assert cycle_three.comparison_refusals({**base, "entries": [entry, {"skill": "t", "change": "narrowed"}]}, tasks=TASKS) == []
    found = cycle_three.comparison_refusals({**base, "entries": [{"skill": "s", "change": "added", "returns": {"success": "a"}}]}, tasks=TASKS)
    assert any("`kind` is one of" in line for line in found) and any("`returns` says what state it returns" in line for line in found)
    local = {"task": "a", "skill": "s", "disposition": "keep_local", "why": "w"}
    assert any("`ground` is one of ['difference', 'cause_undetermined', 'insufficient_evidence']" in line for line in cycle_three.comparison_refusals({**base, "considered": [local]}, tasks=TASKS))
    assert any("what `difference` in the records supports that" in line for line in cycle_three.comparison_refusals({**base, "considered": [{**local, "ground": "difference"}]}, tasks=TASKS))
    assert any("what `difference` in the records supports that" in line for line in cycle_three.comparison_refusals({**base, "considered": [{**local, "ground": "difference", "difference": "d", "records": []}]}, tasks=TASKS))
    assert cycle_three.comparison_refusals({**base, "considered": [{**local, "ground": "difference", "difference": "d", "records": ["a1"]}, {"task": "b", "skill": "t", "disposition": "share_check", "why": "w"}]}, tasks=TASKS) == []


def test_a_curator_may_record_a_divergence_of_undetermined_cause_or_insufficient_evidence():
    """The user's instruction of 2026-12-01 10:50 CST (PROJECT.md D90): 'Please allow it to record "divergence observed,
    cause undetermined" or "insufficient evidence to share."' Neither asks for a difference or a cause."""
    assert cycle_three.FINDINGS == ("shared", "kept_local", "cause_undetermined", "insufficient_evidence") and cycle_three.GROUNDS == ("difference", "cause_undetermined", "insufficient_evidence")
    told = cycle_three.record()
    assert told["findings"] == list(cycle_three.FINDINGS) and told["grounds"] == list(cycle_three.GROUNDS) and "undetermined" in told["causes"]

    # What the comparison found.
    for finding in cycle_three.FINDINGS[:2]:
        assert cycle_three.comparison_refusals({"comparison": comparison(finding=finding)}, tasks=TASKS) == []
    without = comparison()
    del without["finding"]
    assert cycle_three.comparison_refusals({"comparison": without}, tasks=TASKS) == ["`comparison.finding` is one of ['shared', 'kept_local', 'cause_undetermined', 'insufficient_evidence']"]
    assert cycle_three.comparison_refusals({"comparison": comparison(finding="cause_undetermined")}, tasks=TASKS) == ["`comparison.open`: with the finding `cause_undetermined`, the explanations the records leave open"]
    assert cycle_three.comparison_refusals({"comparison": comparison(finding="cause_undetermined", open="o")}, tasks=TASKS) == []
    assert cycle_three.comparison_refusals({"comparison": comparison(finding="insufficient_evidence")}, tasks=TASKS) == ["`comparison.lacking`: with the finding `insufficient_evidence`, what evidence is lacking and what record would supply it"]
    assert cycle_three.comparison_refusals({"comparison": comparison(finding="insufficient_evidence", lacking="l")}, tasks=TASKS) == []

    # On what ground a behaviour is kept in its task.
    base = {"comparison": comparison(finding="insufficient_evidence", lacking="l")}
    local = {"task": "a", "skill": "s", "disposition": "keep_local", "why": "w"}
    assert cycle_three.comparison_refusals({**base, "considered": [{**local, "ground": "insufficient_evidence", "lacking": "l", "records": []}]}, tasks=TASKS) == []
    assert any("what evidence is lacking" in line for line in cycle_three.comparison_refusals({**base, "considered": [{**local, "ground": "insufficient_evidence", "records": []}]}, tasks=TASKS))
    assert cycle_three.comparison_refusals({**base, "considered": [{**local, "ground": "cause_undetermined", "divergence": "d", "open": "o", "records": ["a1"]}]}, tasks=TASKS) == []
    for missing in ({"divergence": "d", "open": "o", "records": []}, {"divergence": "d", "records": ["a1"]}, {"open": "o", "records": ["a1"]}):
        assert any("with the ground `cause_undetermined`" in line for line in cycle_three.comparison_refusals({**base, "considered": [{**local, "ground": "cause_undetermined", **missing}]}, tasks=TASKS)), missing

    # Where what a check found comes from.
    verdict = {"check": "c1", "decision": "retain", "why": "w", "cause": "undetermined"}
    assert any("with the cause `undetermined`, `divergence` names the run and the control step" in line for line in cycle_three.comparison_refusals({**base, "verdicts": [verdict]}, tasks=TASKS))
    assert cycle_three.comparison_refusals({**base, "verdicts": [{**verdict, "divergence": {"run": "v1", "step": 120}}]}, tasks=TASKS) == []


def test_a_verdict_says_where_what_the_check_found_comes_from_and_where_the_record_first_departs():
    base = {"comparison": comparison()}

    assert cycle_three.comparison_refusals({**base, "verdicts": [{"check": "c1", "decision": "retain", "why": "w", "cause": "none"}]}, tasks=TASKS) == []
    assert any("`cause` is one of" in line for line in cycle_three.comparison_refusals({**base, "verdicts": [{"check": "c1", "decision": "retain", "why": "w"}]}, tasks=TASKS))
    assert any("`divergence` names the run and the control step" in line for line in cycle_three.comparison_refusals({**base, "verdicts": [{"check": "c1", "decision": "narrow", "why": "w", "cause": "task_binding"}]}, tasks=TASKS))
    assert cycle_three.comparison_refusals({**base, "verdicts": [{"check": "c1", "decision": "revise", "why": "w", "cause": "later_action", "divergence": {"run": "a1", "step": 120}}]}, tasks=TASKS) == []
    assert set(cycle_three.CAUSES) == {"shared_implementation", "task_binding", "applicability_limit", "later_action", "undetermined", "none"}


# ------------------------------------------------------------------------------------------------------ stretches and challenges
def planner_rows():
    def row(kind, index, step, **more):
        return {"event": "skill_search", "step_index": step, "planner": {"kind": kind, "index": index, **more}}

    return [
        {"event": "reset", "step_index": 0},
        row("step_start", 0, 10, skill="move"), row("step", 0, 120, skill="move", judgement="as_predicted", execution={"evidence": "moved"}, completion={"status": "open"}),
        row("step_start", 1, 120, skill="put"), row("step", 1, 300, skill="put", judgement="failed", execution={"evidence": "not | seen"}, completion={"status": "open"}),
        row("step_start", 2, 300, skill="put"), row("step", 2, 340, skill="put", judgement="as_predicted", execution={"evidence": "seen"}, completion={"status": "holds"}),
        {"event": "action_execution", "step_index": 352},
    ]


def test_the_timeline_tells_which_skill_ran_over_which_control_steps_and_how_each_step_ended():
    steps = cycle_three.timeline(planner_rows())

    assert [(step["skill"], step["from_step"], step["to_step"], step["judgement"]) for step in steps] == [("move", 10, 120, "as_predicted"), ("put", 120, 300, "failed"), ("put", 300, 340, "as_predicted")]
    assert cycle_three.last_step(planner_rows()) == 352
    text = cycle_three.timeline_text(steps)
    assert "| 1 | `put` | 120-300 | `failed` | open | not / seen |" in text
    assert "holds no step of a planner" in cycle_three.timeline_text([])


def test_a_run_that_challenges_a_shared_skill_is_laid_out_and_nothing_is_concluded():
    steps = cycle_three.timeline(planner_rows())
    traces = {
        "r1": {"task": "t", "completed": True, "skills": {"move": {"selected": 1, "executed": 1, "verified": 1}}},
        "r2": {"task": "t", "completed": True, "skills": {"move": {"selected": 1, "executed": 1, "verified": 1}}},
        "r3": {"task": "u", "completed": True, "skills": {"move": {"selected": 1, "executed": 0, "verified": 0}}},
        "r4": {"task": "u", "completed": False, "skills": {"move": {"selected": 1, "executed": 1, "verified": 0}}},
    }
    quiet = [{**step, "judgement": "as_predicted"} for step in steps]
    found = cycle_three.challenges(traces, {"r1": steps, "r2": quiet, "r3": steps, "r4": quiet}, shared=["move"], answers=[{"run": "r2", "principle": 2, "answer": "violated"}, {"run": "r1", "principle": 1, "answer": "met"}])

    assert [(item["run"], item["signs"]) for item in found] == [("r1", ["a_step_ended_otherwise_than_predicted"]), ("r2", ["a_principle_answered_violated"]), ("r4", ["task_not_completed"])]
    first = found[0]
    assert first["first_otherwise"] == {"index": 1, "skill": "put", "from_step": 120, "to_step": 300, "judgement": "failed"} and [step["index"] for step in first["after_it"]] == [2]
    assert first["steps_of_the_skill"] == [{"index": 0, "from_step": 10, "to_step": 120, "judgement": "as_predicted"}] and found[1]["principles_answered_violated"] == [2]
    text = cycle_three.challenges_text(found)
    assert "## `r1` (task `t`), skill `move`" in text and "the first step of the run that ended otherwise than predicted: step 1, `put`, control steps 120-300 (`failed`)" in text
    assert "what a run means for a skill is yours" in text and "caused" not in text and "because" not in text
    assert "No run on record is of this kind." in cycle_three.challenges_text([])


# -------------------------------------------------------------------------------------------------------- what a session opened
def test_what_a_session_opened_is_read_from_its_stream_and_set_beside_what_it_could_open_and_what_it_cites(tmp_path):
    def call(name, **given):
        return json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "x", "name": name, "input": given}]}})

    stream = tmp_path / "stream.jsonl"
    stream.write_text("\n".join([
        "not json", call("Read", file_path="/work/task.md"), call("Read", file_path="/work/tasks/a/part/program.py", offset=100, limit=50), call("Read", file_path="/work/tasks/a/part/program.py"),
        call("Grep", pattern="def ", path="/work/tasks"), call("Read", file_path="/work/tasks/a/trajectories/a1/episode/steps.csv"), call("Read", file_path="/work/tasks/b/records/b1.json"),
        call("Read", file_path="/etc/hostname"), call("Write", file_path="/work/out/curation.json"), call("Read", file_path="/work/out/curation.json"),
    ]) + "\n", encoding="utf-8")
    reads = cycle_three.tool_reads(stream)

    assert [read["tool"] for read in reads] == ["Read", "Read", "Read", "Grep", "Read", "Read", "Read", "Read"] and reads[1] == {"tool": "Read", "path": "tasks/a/part/program.py", "offset": 100, "limit": 50}
    files = ["task.md", "tasks/a/part/program.py", "tasks/b/part/program.py", "tasks/a/trajectories/a1/episode/steps.csv", "tasks/a/records/a1.json", "tasks/b/records/b1.json"]
    handed = {"comparison": {"code": [{"task": "b", "file": "tasks/b/part/program.py"}], "intervals": [{"run": "a1"}, {"run": "b1"}]}, "summary": "see c1"}
    told = cycle_three.access_record(files=files, reads=reads, handed=handed, runs=["a1", "b1", "c1"])

    assert told["could_open"] == {"files": 6, "runs": 3}
    assert told["opened"]["reads"] == 7 and told["opened"]["by_kind"] == {"code": 1, "stretch_of_a_run": 1, "digest": 1, "other": 3} and told["opened"]["not_given"] == ["etc/hostname"]
    assert told["opened"]["own_files_read_again"] == ["out/curation.json"]  # what the session wrote and read again is no file it was given
    assert told["opened"]["runs"] == ["a1", "b1"] and told["opened"]["searches"] == [{"tool": "Grep", "path": "tasks", "pattern": "def "}]
    # The other task's program is cited and was never opened; so is the run c1.
    assert told["cited"]["files_cited_and_not_opened"] == ["tasks/b/part/program.py"] and told["cited"]["runs_cited_and_not_opened"] == ["c1"]


def test_an_export_is_given_by_the_name_a_run_is_handed_by_and_never_without_having_been_made(tmp_path):
    cache = tmp_path / "cache"
    (cache / "run-0001" / "episode").mkdir(parents=True)
    (cache / "run-0001" / "episode" / "steps.csv").write_text("step\n1\n")
    (cache / "run-0001" / "last_step.json").write_text('{"last_step": 1}')

    assert cycle_three.give_runs({"d01": "run-0001"}, cache, tmp_path / "work" / "trajectories") == ["d01"]
    assert (tmp_path / "work" / "trajectories" / "d01" / "episode" / "steps.csv").read_text() == "step\n1\n" and not (tmp_path / "work" / "trajectories" / "d01" / "last_step.json").exists()
    with pytest.raises(ValueError, match="has not been exported"):
        cycle_three.give_runs(["run-0002"], cache, tmp_path / "work" / "more")
    assert cycle_three.export_runs({"run-0001": tmp_path / "nowhere"}, cache) == {"run-0001": 1}  # an export on hand is not made again


def test_one_record_is_exported_once_whatever_the_runs_that_hold_it_are_named(tmp_path, monkeypatch):
    made = []

    def export(job):
        made.append(job)
        target = cycle_three.Path(job[1])
        (target / "episode").mkdir(parents=True)
        (target / "last_step.json").write_text('{"last_step": 7}')
        return target.name

    monkeypatch.setattr(cycle_three, "_export_one", export)
    for name, rows in (("run-a", "one\n"), ("run-b", "one\n"), ("run-c", "another\n")):
        (tmp_path / "public" / name).mkdir(parents=True)
        (tmp_path / "public" / name / "record.jsonl").write_text(rows)
    cache = tmp_path / "cache"

    told = cycle_three.export_runs({name: tmp_path / "public" / name for name in ("run-a", "run-b", "run-c")}, cache, workers=1)
    assert told == {"run-a": 7, "run-b": 7, "run-c": 7} and len(made) == 2  # the two runs of one record share one export
    assert (cache / "run-a").resolve() == (cache / "run-b").resolve() != (cache / "run-c").resolve()
    cycle_three.export_runs({"run-a": tmp_path / "public" / "run-a"}, cache, workers=1)
    assert len(made) == 2


def test_the_texts_of_the_third_version_are_put_into_texts_that_have_their_headings_once():
    with pytest.raises(ValueError, match="exactly one"):
        cycle_three.proposer_text("a text without the headings")
    assert learning_cycle.PROPOSAL_FILE == "proposal.json" and cycle_three.VERSION == 3


def test_a_ring_kept_for_the_actors_revision_leaves_the_proposers_session_to_the_ordinary_rule():
    from test_cycle_harness_2 import rule_state

    # 3,000,000 left, a ring of 900,000 of which 500,000 are left; the estimates of the roles as registered.
    both = rule_state(ring_fence_left=400_000, proposer_triggers={"review_after_success": ["r1"]})
    kept = {**both, "ring_fence_kinds": ["pass_actor"]}
    assert learning_cycle.next_step(both).get("role") == learning_cycle.next_step(kept).get("role") == "proposer"
    # A run the Actor has not seen: within a ring both roles draw on, 400,000 do not hold a revision; the ring of the Actor alone is asked the same.
    unseen = {**both, "proposer_triggers": {}, "unseen_runs": ["r1"]}
    assert learning_cycle.next_step(unseen).get("role") != "actor" and learning_cycle.next_step({**unseen, "ring_fence_left": 900_000, "ring_fence_kinds": ["pass_actor"]}).get("role") == "actor"
    # The Proposer of a ring kept for the Actor is opened only when it leaves that ring untouched.
    short = {**kept, "tokens_left": kept["estimates"]["proposer"] + 300_000}
    assert learning_cycle.next_step(short).get("role") != "proposer" and learning_cycle.next_step({**short, "ring_fence_kinds": ["pass_proposer", "pass_actor"], "ring_fence_left": 400_000}).get("role") == "proposer"


def test_a_session_that_corrects_a_refused_hand_over_is_opened_on_the_estimate_of_a_correction():
    from test_cycle_harness_2 import rule_state

    # The Actor's revision used 550,000 of a ring of 900,000 kept for it, and its hand-over was refused for its form.
    after = rule_state(ring_fence_left=350_000, ring_fence_kinds=["pass_actor"], proposer_triggers={}, unseen_runs=["r1"])
    assert learning_cycle.next_step(after).get("role") != "actor"  # a whole session does not fit what the ring still holds
    mended = {**after, "correcting": "actor", "estimates": {**after["estimates"], "correction": 150_000}}
    assert learning_cycle.next_step(mended).get("role") == "actor"
    # The estimate of a correction is for the role whose hand-over was refused, and for no other.
    assert learning_cycle.next_step({**mended, "correcting": "curator"}).get("role") != "actor"


def test_how_a_runs_motions_were_sent_is_read_from_its_first_public_row_and_told_as_a_table(tmp_path):
    for name, first in (("old", {"task": "t"}), ("new", {"task": "t", "motion_tracking": {"pace_rad": 0.005}})):
        (tmp_path / name).mkdir()
        (tmp_path / name / "record.jsonl").write_text(json.dumps(first) + "\n" + json.dumps({"event": "x"}) + "\n")

    assert cycle_three.followed(tmp_path / "new") is True and cycle_three.followed(tmp_path / "old") is False
    with pytest.raises(ValueError, match="no public record"):
        cycle_three.followed(tmp_path)
    text = cycle_three.sending_text({"a": {"r2": True, "r1": False}, "b": {}}, note="Session `x2` is the part of session `x` unchanged.")
    assert "| `r1` | a waypoint a step |\n| `r2` | followed |" in text and "## `b`" not in text and "Session `x2` is the part of session `x` unchanged." in text
    assert "No run is on record." in cycle_three.sending_text({})
    given = cycle_three.proposer_text(proposer(trigger="review_after_success", second=True))
    assert "- `sending.md`: how the host sent the motions of each run on record." in given and "the code may be the same and the way its motions were\n  sent not" in given
    assert "- `sending.md`:" in cycle_three.curator_text(curator(trigger="local_revision_may_transfer", second=True))
    for word in NOT_TOLD:
        assert word not in cycle_three.SENDING_GIVEN + text, word


def test_a_success_is_reviewed_as_such_whatever_else_the_records_hold():
    traces = {"r1": {"completed": True, "contradicted": False, "skills": {"move": {"registered": 1, "selected": 1}, "spare": {"registered": 1, "selected": 0}}}}
    second = learning_cycle.proposer_triggers(traces=traces, runs_of_current_code=["r1"], notes="an assumption", review=True)
    third = learning_cycle.proposer_triggers(traces=traces, runs_of_current_code=["r1"], notes="an assumption", review=True, review_first=True)

    # The second version called the session on the skill that was never selected; the third calls it to review the success, and tells the rest as facts.
    assert list(second) == ["untested_assumption"] and set(third) == {"untested_assumption", "review_after_success"}
    from test_cycle_harness_2 import rule_state

    state = rule_state(proposer_triggers=third)
    assert learning_cycle.next_step(state)["trigger"] == "untested_assumption" and learning_cycle.next_step({**state, "review_first": True})["trigger"] == "review_after_success"
    # A run that failed its task, or a step that ended otherwise than predicted, is no success to review.
    failed = {"r1": {**traces["r1"], "completed": False}}
    assert "review_after_success" not in learning_cycle.proposer_triggers(traces=failed, runs_of_current_code=["r1"], notes=None, review=True, review_first=True)
    text = cycle_three.proposer_text(proposer(trigger="review_after_success", second=True), also=["untested_assumption"])
    assert "You are called to review that success" in text and "Nothing on record calls for a trial" not in text and "the session that wrote the code left no question" not in text
    assert "none of\nthem is the reason you are called" in text and "- a skill the task registers has been selected in no run on record" in text
    plain = cycle_three.proposer_text(proposer(trigger="review_after_success", second=True))
    assert "You are called to review that success" in plain and "The records also hold the following" not in plain

