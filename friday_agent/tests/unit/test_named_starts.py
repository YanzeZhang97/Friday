"""An expectation read at the starts it names (framework 0.47.0, version 10 of the Actor's harness).

The user's instruction of 2026-12-09 on the first of the two faults of the host that round 40 recorded
(`records/2026-12-09-round-40-closeout/harness-review.md`, section 1): "fix how the host checks an Actor's prediction
that a measured behavior will stay the same at particular development starts after a revision. The Actor should be
able to identify those starts before the retest. Judge the prediction against the matched before-and-after records
for the starts it actually named. An unrelated unchanged start cannot establish the prediction, and a missing pair
should remain unverified."

The rule of 0.46.1 read an expectation at `some_starts` by the matched pairs in which its measure differs. With the
direction `same` a pair that is looked at never shows the direction, so `as_expected` could not be reached: the first
test holds that reading as it was, for a cycle registered with an earlier version of the Actor's harness.

The user's answer to the first acceptance, of the same day ("I agree with the named-start fix. Please finish the following
five items"), is what the second half of this file holds: every start an expectation names is read by itself, with the
two counts ("keep `same` exact and record the actual counts"); a start without both runs is untested there, with the
side that is missing ("preserve the finding for that start and mark the other untested"); a prediction of a revision
that the runs do not show, or could not test, is reported to the review and opens nothing by itself ("That discrepancy
alone should neither open an extra Proposer pass nor consume a question. Keep independent evidence actionable"); and
the Proposer is told what was predicted, at which start, and what was measured, apart from what a skill's declaration
predicts ("If both happened, report both").

The starts, the runs and the numbers are made up.
"""

from __future__ import annotations

import copy
import hashlib
from typing import Any

import pytest

from friday_agent import cycle_three, history, learning_cycle, quality_feedback, quality_principles, transfer_round
from friday_agent.cycle_core import Core
from test_cycle_five_host import Host

UNVERIFIED = "no_matched_run_at_a_named_start"


def digest(steps: int | None, *, candidates: int = 3, evaluations: int = 15, solver: int = 6) -> dict[str, Any]:
    return {"planner_end": {"counters": {"candidates": candidates, "condition_evaluations": evaluations, "solver_calls_planning": solver, "execution_attempts": 1}},
            "end": {"control_steps": steps}, "plans": [["place"]], "steps": [{"skill": "place", "judgement": "as_predicted", "at_step": 10}]}


def pair(start: str, before: int | None, after: int | None, **more: Any) -> dict[str, Any]:
    told = learning_cycle.pair_of(learning_cycle.run_measures(digest(before)), learning_cycle.run_measures(digest(after, **more)))
    return {**told, "start": start, "parent": f"{start}-before", "revised": f"{start}-after", "completed": [True, True]}


def expects(**changes: Any) -> dict[str, Any]:
    told = {"skill": "place", "what": "the approach is lowered where the first side is blocked", "measure": "control_steps", "direction": "same", "applies": "some_starts",
            "condition": "the start at which the first side is free", "starts": ["d51"], "evidence": [], "predicts": "the same steps as before"}
    told.update(changes)
    return {key: value for key, value in told.items() if value is not None}


def read(item: dict[str, Any], pairs: list[dict[str, Any]], *, named: bool = True, **more: Any) -> dict[str, Any]:
    return learning_cycle.expectation_results({"expectations": [item], "questions": []}, pairs, named=named, **more)[0]


MET = {"1": "met", "2": "met"}


def beside(told: dict[str, Any], *, signs: Any = (), answers: Any = None, attempts: Any = None, completed: Any = None) -> dict[str, Any]:
    """A matched pair with what the records hold beside its measures: the signs of the run of the changed code, and what the two principles were answered for the two runs."""
    more = {"signs": list(signs), "answers": [dict(MET), dict(MET)] if answers is None else [dict(item) for item in answers]}
    if attempts is not None:
        more["execution_attempts"] = list(attempts)
    if completed is not None:
        more["completed"] = list(completed)
    return {**told, **more}


# The three cases of the instruction: the Actor predicts that the control steps stay the same at d51.
D51_SAME = [pair("d51", 700, 700), pair("d52", 760, 820)]          # d51 stays the same; d52, which the revision was written for, changes
D51_CHANGED = [pair("d51", 700, 742), pair("d52", 760, 760)]       # d51 changes; d52 stays the same
D51_MISSING = [pair("d52", 760, 760)]                              # no matched runs from d51; d52 stays the same


def trace(*, completed: bool = True, contradicted: bool = False, selected: int = 1) -> dict[str, Any]:
    return {"task": "t1", "part": "0002", "completed": completed, "contradicted": contradicted,
            "skills": {"place": {"available": True, "registered": True, "selected": selected, "executed": selected, "done": selected, "verified": selected}}}


# ---------------------------------------------------------------------------------- the reading of 0.46.1, as it was
def test_without_named_starts_same_at_some_starts_is_read_as_0_46_1_read_it_and_never_as_expected():
    for pairs, status, starts in ((D51_SAME, "not_as_expected", ["d52"]), (D51_CHANGED, "not_as_expected", ["d51"]), (D51_MISSING, "condition_not_met_by_any_run", []),
                                  ([pair("d51", 700, 700), pair("d52", 760, 760)], "condition_not_met_by_any_run", [])):
        told = read(expects(), pairs, named=False)
        assert (told["status"], told["starts"]) == (status, starts)
        # A cycle of an earlier version of the Actor's harness is told what it was told: the same keys, and nothing of a name.
        assert sorted(told) == ["applies", "condition", "direction", "measure", "skill", "starts", "status", "what"]
        assert learning_cycle.expectation_results({"expectations": [expects()], "questions": []}, pairs) == [told]


# ---------------------------------------------------------------------------------- the three cases
def test_a_start_that_is_named_and_stays_the_same_supports_the_expectation_whatever_another_start_shows():
    told = read(expects(), D51_SAME)

    assert told["status"] == "as_expected" and told["starts"] == ["d51"] and told["named"] == ["d51"]
    assert told["unmatched"] == [] and told["otherwise"] == []
    # The start is read by itself, and the two counts are on record with the runs they are of.
    assert told["at"] == [{"start": "d51", "reading": "as_expected", "before": 700, "after": 700, "original": "d51-before", "revised": "d51-after", "completed": [True, True], "execution_attempts": [1, 1], "same_plans": True}]


def test_an_unrelated_start_that_stays_the_same_cannot_establish_an_expectation_whose_own_start_changed():
    told = read(expects(), D51_CHANGED)

    assert told["status"] == "not_as_expected" and told["starts"] == ["d51"] and told["otherwise"] == ["d51"]
    assert "d52" not in told["starts"] and [entry["start"] for entry in told["at"]] == ["d51"]
    assert (told["at"][0]["reading"], told["at"][0]["before"], told["at"][0]["after"]) == ("not_as_expected", 700, 742)


def test_a_named_start_without_a_matched_pair_is_untested_there_and_the_side_that_is_missing_is_told():
    # The user: "If `d51` has an original run but no revised run, record the prediction there as untested."
    sides = {"d51": {"original": "d51-before", "revised": None, "not_valid": {"revised": ["d51-after", "d51-after-r2"]}}}
    told = read(expects(), D51_MISSING, sides=sides)

    assert told["status"] == UNVERIFIED == learning_cycle.UNVERIFIED and told["starts"] == [] and told["unmatched"] == ["d51"] and told["otherwise"] == []
    assert told["at"] == [{"start": "d51", "reading": "untested", "missing": ["revised"], "original": "d51-before", "revised": None, "not_valid": {"revised": ["d51-after", "d51-after-r2"]}}]
    assert learning_cycle.UNTESTED == "untested" and learning_cycle.SIDES == ("original", "revised")
    # The other side, and both.
    assert read(expects(), D51_MISSING, sides={"d51": {"original": None, "revised": "d51-after"}})["at"][0]["missing"] == ["original"]
    assert read(expects(), D51_MISSING, sides={"d51": {"original": None, "revised": None}})["at"][0]["missing"] == ["original", "revised"]
    # Where the host tells nothing of the two sides, neither is known to be on record.
    for nothing in (read(expects(), D51_MISSING), read(expects(), [])):
        assert nothing["status"] == UNVERIFIED and nothing["at"] == [{"start": "d51", "reading": "untested", "missing": ["original", "revised"], "original": None, "revised": None}]
    # A pair in which one run gives no value of the measure is no matched pair for that measure: the run is named, and its value is what is missing.
    valueless = read(expects(), [pair("d51", 700, None), pair("d52", 760, 760)])
    assert valueless["status"] == UNVERIFIED and valueless["at"] == [{"start": "d51", "reading": "untested", "missing": ["revised"], "original": "d51-before", "revised": "d51-after"}]


def test_of_two_named_starts_the_finding_at_the_one_with_a_pair_stands_and_the_other_is_untested():
    # The user: "If the Actor named two starts and only one has a usable pair, preserve the finding for that start and mark the other untested."
    both = expects(starts=["d51", "d52"])
    sides = {"d52": {"original": "d52-before", "revised": None}}

    assert read(both, [pair("d51", 700, 700), pair("d52", 760, 760), pair("d53", 500, 900)])["status"] == "as_expected"
    partly = read(both, [pair("d51", 700, 700), pair("d53", 500, 500)], sides=sides)
    assert (partly["status"], partly["starts"], partly["unmatched"], partly["otherwise"]) == (UNVERIFIED, ["d51"], ["d52"], [])       # d53 is not named: it shows nothing of it
    assert [(entry["start"], entry["reading"]) for entry in partly["at"]] == [("d51", "as_expected"), ("d52", "untested")]
    assert (partly["at"][0]["before"], partly["at"][0]["after"]) == (700, 700) and partly["at"][1]["missing"] == ["revised"] and partly["at"][1]["original"] == "d52-before"
    against = read(both, [pair("d51", 989, 990)], sides=sides)
    assert (against["status"], against["otherwise"], against["unmatched"]) == ("not_as_expected", ["d51"], ["d52"])     # what is on record against it stands
    assert [(entry["start"], entry["reading"]) for entry in against["at"]] == [("d51", "not_as_expected"), ("d52", "untested")]
    # The order is the order the session named them in, whatever the order of the pairs.
    assert [entry["start"] for entry in read(expects(starts=["d52", "d51"]), [pair("d51", 700, 700), pair("d52", 760, 760)])["at"]] == ["d52", "d51"]


def test_same_is_exact_and_the_two_counts_are_on_record_with_what_the_records_hold_beside_them():
    # The user: "When the Actor explicitly predicts identical `control_steps`, keep `same` exact and record the actual counts. If 989 becomes
    # 990 while the same action succeeds on the first attempt and both quality verdicts remain `met`, the step-count prediction was missed by one."
    one_more = read(expects(), [beside(pair("d51", 989, 990))])
    assert one_more["status"] == "not_as_expected" and one_more["otherwise"] == ["d51"]
    assert one_more["at"] == [{"start": "d51", "reading": "not_as_expected", "before": 989, "after": 990, "original": "d51-before", "revised": "d51-after", "completed": [True, True], "execution_attempts": [1, 1],
                               "same_plans": True, "signs": [], "answers": [MET, MET]}]
    assert read(expects(), [beside(pair("d51", 989, 989))])["status"] == "as_expected" and read(expects(), [beside(pair("d51", 989, 988))])["status"] == "not_as_expected"
    # No tolerance is applied to any measure or direction, and none is told: the reading is the comparison of the two numbers.
    assert read(expects(direction="fewer"), [pair("d51", 989, 989)])["status"] == "not_as_expected" and read(expects(direction="more"), [pair("d51", 989, 990)])["status"] == "as_expected"
    # What the existing records hold of the run of the changed code is carried with the reading: a sign there is independent evidence.
    failed = read(expects(), [beside(pair("d51", 989, 1410), signs=["a_step_ended_otherwise_than_predicted", "a_principle_answered_violated"], answers=[MET, {"1": "met", "2": "violated"}], attempts=[1, 3])])
    assert failed["at"][0]["signs"] == ["a_step_ended_otherwise_than_predicted", "a_principle_answered_violated"] and failed["at"][0]["execution_attempts"] == [1, 3] and failed["at"][0]["answers"][1]["2"] == "violated"


def test_fewer_and_more_are_read_at_named_starts_the_same_way_and_without_a_name_as_before():
    fewer = expects(direction="fewer", starts=["d52"], condition="the start at which the first side is blocked")
    pairs = [pair("d51", 700, 640), pair("d52", 760, 760)]

    assert read(fewer, pairs)["status"] == "not_as_expected"                      # 0.46.1 read `as_expected` from d51, the only pair that differs
    assert read(fewer, pairs, named=False)["status"] == "as_expected"
    assert read(expects(direction="fewer", starts=["d51"]), pairs)["status"] == "as_expected"
    # An expectation of fewer or more that names no start is tested by the pairs in which the measure differs, as it was; the counts of the pairs it was read at are on record.
    for starts in ([], None):
        unnamed = read(expects(direction="fewer", starts=starts), pairs)
        assert (unnamed["status"], unnamed["starts"], unnamed["otherwise"]) == ("as_expected", ["d51"], []) and "named" not in unnamed and "unmatched" not in unnamed
        assert [(entry["start"], entry["reading"], entry["before"], entry["after"]) for entry in unnamed["at"]] == [("d51", "as_expected", 700, 640)]
        unmet = read(expects(direction="more", starts=starts), [pair("d51", 700, 700)])
        assert (unmet["status"], unmet["at"], unmet["otherwise"]) == ("condition_not_met_by_any_run", [], [])
    missed = read(expects(direction="more", starts=None), pairs)
    assert (missed["status"], missed["otherwise"]) == ("not_as_expected", ["d51"]) and (missed["at"][0]["before"], missed["at"][0]["after"]) == (700, 640)
    # An expectation at every start is read at every matched pair, as it was, with the counts of each.
    every = expects(applies="every_start", starts=None, condition=None)
    told = read(every, D51_SAME)
    assert (told["status"], told["starts"], told["otherwise"]) == ("not_as_expected", ["d51", "d52"], ["d52"])
    assert [(entry["start"], entry["reading"], entry["before"], entry["after"]) for entry in told["at"]] == [("d51", "as_expected", 700, 700), ("d52", "not_as_expected", 760, 820)]
    assert read(every, [pair("d51", 700, 700), pair("d52", 760, 760)])["status"] == "as_expected"
    nothing = read(every, [])
    assert (nothing["status"], nothing["at"], nothing["otherwise"]) == ("no_matched_run", [], [])
    # A cycle of an earlier version is told none of this: the keys of 0.46.1 and no other.
    assert sorted(read(every, D51_SAME, named=False)) == ["applies", "condition", "direction", "measure", "skill", "starts", "status", "what"]


# ---------------------------------------------------------------------------------- the form
def refusals(item: dict[str, Any], starts: Any = ("d51", "d52")) -> list[str]:
    return learning_cycle.expectation_refusals({"expectations": [item], "questions": []}, revised_skills=["place"], said=True, runs=["d51-0002"], **({} if starts is None else {"starts": list(starts)}))


def test_an_expectation_of_same_at_some_starts_names_starts_the_session_was_told():
    assert refusals(expects()) == [] and refusals(expects(starts=["d51", "d52"])) == []
    # The user: "If it omits them, use its existing correction opportunity and say exactly what it needs to supply."
    for missing in (None, []):
        assert refusals(expects(starts=missing)) == [
            'expectation 1: with `"direction": "same"` and `"applies": "some_starts"`, add `"starts"`: a list of at least one of the names `retest.md` lists (`d51`, `d52`), the starts at which you predict that '
            '`control_steps` stays the same. The expectation is read at the starts it names and at no other. If you predict it of every start, write `"applies": "every_start"` in its place']
    assert refusals(expects(starts=["d59"])) == ["expectation 1: `starts` names `d59`, which is no start `retest.md` lists (it lists `d51`, `d52`)"]
    for wrong in ("d51", ["d51", "d51"], [1], {"d51": True}):
        assert refusals(expects(starts=wrong)) == ["expectation 1: `starts` is a list of names of starts `retest.md` lists (`d51`, `d52`), each once"]
    assert refusals(expects(applies="every_start", condition=None)) == ["expectation 1: `starts` goes with `some_starts`: an expectation at `every_start` is read at every start, so leave `starts` out or write `\"applies\": \"some_starts\"`"]
    # Fewer and more may name starts, and need not.
    assert refusals(expects(direction="fewer")) == [] and refusals(expects(direction="more", starts=None)) == [] and refusals(expects(direction="fewer", starts=[])) == []
    assert refusals(expects(direction="more", starts=["d59"])) == ["expectation 1: `starts` names `d59`, which is no start `retest.md` lists (it lists `d51`, `d52`)"]
    # No start the session could name: the refusal says what can be stated in its place.
    assert refusals(expects(starts=None), starts=()) == [
        "expectation 1: `retest.md` lists no start, so an expectation of `same` at `some_starts` has no start it could name and cannot be read: state it at `every_start`, or state another expectation of this skill"]
    assert refusals(expects(direction="fewer", starts=["d51"]), starts=()) == ["expectation 1: `starts` names `d51`, which is no start `retest.md` lists (it lists none)"]


def test_a_session_of_an_earlier_version_is_not_asked_for_starts():
    assert refusals(expects(starts=None), starts=None) == [] and refusals(expects(starts=["anything"]), starts=None) == []


# ---------------------------------------------------------------------------------- what follows from a reading
def triggers(results: list[dict[str, Any]], *, second_pass: bool = True, traces: dict[str, Any] | None = None, **more: Any) -> dict[str, list[str]]:
    traces = traces or {"r1": trace(), "r2": trace()}
    return learning_cycle.proposer_triggers(traces=traces, runs_of_current_code=sorted(traces), notes=None, second_pass=second_pass, revised_skills=["place"], expectations=results, **more)


def results(pairs: list[dict[str, Any]], *, named: bool = True) -> list[dict[str, Any]]:
    return learning_cycle.expectation_results({"expectations": [expects()], "questions": []}, pairs, named=named)


def test_a_supported_expectation_is_no_trigger_and_the_reading_of_0_46_1_was_one():
    assert triggers(results(D51_SAME), predictions_reported=True) == {} and learning_cycle.prediction_lines(results(D51_SAME)) == []
    before = triggers(results(D51_SAME, named=False))
    assert list(before) == ["contradicted_prediction"] and before["contradicted_prediction"] == ["an expectation of the last revision that the matched runs do not show: the approach is lowered where the first side is blocked"]
    # In the first pass, and in a cycle of the third version or later at every pass, a success is reviewed as such and nothing else holds.
    assert triggers(results(D51_SAME), second_pass=False, review=True, review_first=True, predictions_reported=True) == {"review_after_success": ["r1", "r2"]}
    assert list(triggers(results(D51_SAME, named=False), second_pass=False, review=True, review_first=True)) == ["contradicted_prediction"]


ONE_MORE = [beside(pair("d51", 989, 990))]          # the user's example: 989 becomes 990, the same plans, one attempt, both principles met


def test_a_prediction_the_runs_do_not_show_or_could_not_test_is_reported_and_opens_nothing_by_itself():
    # The user: "That discrepancy alone should neither open an extra Proposer pass nor consume a question." And of a missing pair: "A missing
    # pair alone should neither consume a question nor automatically schedule a run."
    for pairs in (ONE_MORE, D51_CHANGED, D51_MISSING, [pair("d51", 700, 700)]):
        named = expects(starts=["d51", "d52"]) if len(pairs) == 1 and pairs[0]["control_steps"] == [700, 700] else expects()
        found = learning_cycle.expectation_results({"expectations": [named], "questions": []}, pairs, named=True)
        assert found[0]["status"] in ("not_as_expected", UNVERIFIED)
        assert triggers(found, predictions_reported=True) == {}                                                          # the rule of a pass that only a trigger opens: nothing holds
        assert learning_cycle.next_step(state_of(triggers(found, predictions_reported=True)))["step"] == "stop"
        # A cycle of the third version or later offers each question of a task as the review of a success: that review holds as it does
        # when every prediction was met, and it is what the session is called on.
        first = triggers(found, second_pass=False, review=True, review_first=True, predictions_reported=True)
        assert first == {"review_after_success": ["r1", "r2"]} == triggers(results(D51_SAME), second_pass=False, review=True, review_first=True, predictions_reported=True)
        assert len(learning_cycle.prediction_lines(found)) == 1                                                          # and it is reported
    # An expectation at every start that the runs do not show is reported the same way, and one that no pair could test.
    every = learning_cycle.expectation_results({"expectations": [expects(applies="every_start", starts=None, condition=None)], "questions": []}, D51_SAME, named=True)
    assert every[0]["status"] == "not_as_expected" and triggers(every, predictions_reported=True) == {} and len(learning_cycle.prediction_lines(every)) == 1
    # The readings of a cycle of an earlier version are triggers as they were: nothing of this reaches them.
    assert list(triggers(results(D51_CHANGED, named=False))) == ["contradicted_prediction"] and list(triggers(results([pair("d51", 700, 700)], named=False))) == ["untested_assumption"]


def test_independent_evidence_opens_its_pass_as_it_did_beside_a_prediction_that_is_only_reported():
    # The user: "Keep independent evidence actionable, such as repeated failed attempts, a contradicted skill effect, or a quality violation."
    for found in (results(D51_SAME), results(ONE_MORE), results(D51_MISSING)):
        assert triggers(found, predictions_reported=True, questions=["Is the far side ever the only free one?"]) == {"open_question": ["Is the far side ever the only free one?"]}
        assert triggers(found, predictions_reported=True, traces={"r1": trace(), "r2": trace(completed=False)}) == {"task_not_completed": ["r2"]}
        # A skill that ended otherwise than its declaration predicted (a failed attempt is one): the run is what the trigger names, and nothing of the prediction.
        assert triggers(found, predictions_reported=True, traces={"r1": trace(), "r2": trace(contradicted=True)}) == {"contradicted_prediction": ["r2"]}
        assert triggers(found, predictions_reported=True, traces={"r1": trace(selected=0), "r2": trace(selected=0)}) == {"untested_assumption": ["added or changed by the last revision and selected in no run of it: place"]}
        # With a review offered at every pass, a contradicted skill effect or a task that was not completed is what the session is called on, and no review.
        assert list(triggers(found, predictions_reported=True, second_pass=False, review=True, review_first=True, traces={"r1": trace(), "r2": trace(contradicted=True)})) == ["contradicted_prediction"]
        called = learning_cycle.next_step(state_of(triggers(found, predictions_reported=True, second_pass=False, review=True, review_first=True, traces={"r1": trace(), "r2": trace(completed=False)}), review_first=True))
        assert (called["role"], called["trigger"], called["records"]) == ("proposer", "task_not_completed", ["r2"])
    # An expectation under a condition in words that no matched run met stays an untested assumption (PROJECT.md D72): a decision-relevant condition remains untested.
    unmet = learning_cycle.expectation_results({"expectations": [expects(), expects(what="the far side is tried first", direction="fewer", starts=None, condition="starts at which both near sides are blocked")], "questions": []},
                                               [pair("d51", 700, 700), pair("d52", 760, 760)], named=True)
    assert [item["status"] for item in unmet] == ["as_expected", "condition_not_met_by_any_run"]
    assert triggers(unmet, predictions_reported=True) == {"untested_assumption": ["expected of the last revision under a condition no matched run met: the far side is tried first (when: starts at which both near sides are blocked)"]}


def state_of(found: dict[str, list[str]], **more: Any) -> dict[str, Any]:
    return {"unseen_runs": [], "trials_left": 2, "passes_left": 1, "sessions_left": {"proposer": 1, "actor": 1, "curator": 1}, "proposer_stopped": False, "proposer_triggers": found, "curator_triggers": {},
            "tokens_left": 10_000_000, "reserve_tokens": 0, "estimates": {"proposer": 1, "actor": 1, "curator": 1}, "later": {}, **more}


def test_the_fixed_rule_opens_no_pass_on_a_prediction_and_opens_it_on_a_reason_that_holds():
    assert learning_cycle.next_step(state_of(triggers(results(D51_SAME), predictions_reported=True)))["step"] == "stop"
    before = learning_cycle.next_step(state_of(triggers(results(D51_SAME, named=False))))
    assert (before["step"], before["role"], before["trigger"]) == ("session", "proposer", "contradicted_prediction")            # what 0.46.1 did with the same runs
    for pairs in (D51_CHANGED, D51_MISSING, ONE_MORE):
        assert learning_cycle.next_step(state_of(triggers(results(pairs), predictions_reported=True))) == {"step": "stop", "why": ["no trigger holds: nothing on record calls for a trial, a revision or a change of the library"]}
    asked = learning_cycle.next_step(state_of(triggers(results(ONE_MORE), predictions_reported=True, questions=["Is the far side ever the only free one?"])))
    assert (asked["role"], asked["trigger"], asked["records"]) == ("proposer", "open_question", ["Is the far side ever the only free one?"])
    # A cycle of the third version or later: the Proposer's next question is called as the review of a success, whatever was predicted.
    for pairs in (D51_SAME, ONE_MORE, D51_MISSING):
        review = learning_cycle.next_step(state_of(triggers(results(pairs), predictions_reported=True, second_pass=False, review=True, review_first=True), review_first=True))
        assert (review["trigger"], review["records"]) == ("review_after_success", ["r1", "r2"])
    # And when no question of the task is left, no session of the Proposer follows from any of them.
    for pairs in (D51_SAME, ONE_MORE, D51_MISSING):
        none_left = learning_cycle.next_step(state_of(triggers(results(pairs), predictions_reported=True, second_pass=False, review=True, review_first=True), review_first=True, passes_left=0))
        assert none_left["step"] == "stop"


# ---------------------------------------------------------------------------------- what the review is told
PLAIN_BESIDE = "Beside it, from the same two runs: both completed the task; the planner chose the same plans; execution attempts 1 and 1."      # a pair that carries no sign and no answer
MEASURED_989 = "Measured at `d51`: 989 with the code before the change (`d51-before`) and 990 with the changed code (`d51-after`), 1 more: not as predicted."
BESIDE_989 = ("Beside it, from the same two runs: both completed the task; the planner chose the same plans; execution attempts 1 and 1; the principles were answered 1 `met`, 2 `met` before the change and "
              "1 `met`, 2 `met` after it; the run of the changed code shows no sign of a counterexample.")


def test_the_review_is_told_what_was_predicted_at_which_start_and_what_was_measured():
    # The user: "If a revision prediction misses, report what the Actor predicted, at which start, and what was measured."
    assert learning_cycle.prediction_lines(results(ONE_MORE)) == [f"- Predicted of `place`: `control_steps` the same at `d51`. {MEASURED_989} {BESIDE_989}"]
    assert learning_cycle.prediction_account(results(ONE_MORE)[0]) == [f"{MEASURED_989} {BESIDE_989}"]
    # Independent evidence in the run of the changed code is told beside the counts, in the words of the signs.
    failed = results([beside(pair("d51", 989, 1410), signs=["task_not_completed", "a_step_ended_otherwise_than_predicted", "a_principle_answered_violated"], answers=[MET, {"1": "met", "2": "violated"}], attempts=[1, 3], completed=[True, False])])
    assert learning_cycle.prediction_lines(failed) == [
        "- Predicted of `place`: `control_steps` the same at `d51`. Measured at `d51`: 989 with the code before the change (`d51-before`) and 1,410 with the changed code (`d51-after`), 421 more: not as predicted. "
        "Beside it, from the same two runs: the code before the change completed the task and the changed code did not; the planner chose the same plans; execution attempts 1 and 3; the principles were answered "
        "1 `met`, 2 `met` before the change and 1 `met`, 2 `violated` after it; the run of the changed code shows: the task was not completed at its end, a step ended otherwise than its skill's declaration predicts, "
        "a principle was answered `violated`."]
    # Two named starts of which one has both runs: what was found there is told with the start that is untested, and which run of it is missing.
    partly = learning_cycle.expectation_results({"expectations": [expects(starts=["d51", "d52"])], "questions": []}, [pair("d51", 700, 700)], named=True,
                                                sides={"d52": {"original": "d52-before", "revised": None, "not_valid": {"revised": ["d52-after", "d52-after-r2"]}}})
    assert learning_cycle.prediction_lines(partly) == [
        "- Predicted of `place`: `control_steps` the same at `d51`, `d52`. Measured at `d51`: 700 with the code before the change (`d51-before`) and 700 with the changed code (`d51-after`), the same: as predicted. "
        "Untested at `d52`: of the two runs from that start, the run of the code before the change is `d52-before`; the run of the changed code is not on record (`d52-after`, `d52-after-r2` were not valid). "
        "No run is planned to test it."]
    other_side = learning_cycle.expectation_results({"expectations": [expects()], "questions": []}, [], named=True, sides={"d51": {"original": None, "revised": "d51-after", "not_valid": {"original": ["d51-before"]}}})
    assert learning_cycle.prediction_lines(other_side) == [
        "- Predicted of `place`: `control_steps` the same at `d51`. Untested at `d51`: of the two runs from that start, the run of the code before the change is not on record (`d51-before` was not valid); "
        "the run of the changed code is `d51-after`. No run is planned to test it."]
    neither = learning_cycle.expectation_results({"expectations": [expects()], "questions": []}, [], named=True)
    assert learning_cycle.prediction_lines(neither)[0].endswith("Untested at `d51`: of the two runs from that start, the run of the code before the change is not on record; the run of the changed code is not on record. No run is planned to test it.")
    # An expectation at every start: the starts that show otherwise, and the others in one clause; one no pair could test.
    every = expects(applies="every_start", starts=None, condition=None, direction="fewer")
    told = learning_cycle.expectation_results({"expectations": [every], "questions": []}, [pair("d51", 700, 640), pair("d52", 760, 820), pair("d53", 500, 400)], named=True)
    assert learning_cycle.prediction_lines(told) == [
        "- Predicted of `place`: `control_steps` fewer at every start. Measured at `d52`: 760 with the code before the change (`d52-before`) and 820 with the changed code (`d52-after`), 60 more: not as predicted. "
        f"{PLAIN_BESIDE} At the other matched starts (`d51`, `d53`) the runs show it."]
    assert learning_cycle.prediction_lines(learning_cycle.expectation_results({"expectations": [every], "questions": []}, [], named=True)) == [
        "- Predicted of `place`: `control_steps` fewer at every start. Untested: no matched runs are on record. No run is planned to test it."]
    unnamed = learning_cycle.expectation_results({"expectations": [expects(direction="more", starts=None)], "questions": []}, [pair("d51", 700, 640), pair("d52", 760, 760)], named=True)
    assert learning_cycle.prediction_lines(unnamed) == [
        f"- Predicted of `place`: `control_steps` more at some starts. Measured at `d51`: 700 with the code before the change (`d51-before`) and 640 with the changed code (`d51-after`), 60 fewer: not as predicted. {PLAIN_BESIDE}"]
    # A prediction the runs show, and one under a condition in words that no run met (which the records tell as an untested assumption), add no line; a reading of an earlier version adds none.
    met_and_unmet = learning_cycle.expectation_results({"expectations": [expects(), expects(direction="fewer", starts=None)], "questions": []}, [pair("d51", 700, 700)], named=True)
    assert [item["status"] for item in met_and_unmet] == ["as_expected", "condition_not_met_by_any_run"] and learning_cycle.prediction_lines(met_and_unmet) == []
    assert learning_cycle.prediction_lines(results(D51_CHANGED, named=False)) == [] and learning_cycle.prediction_lines([]) == []


OPERATIONS = learning_cycle.Operations(starts=("d51", "d52"), movable=("mug",), references=("plate", "mug"))
SKILL_SENTENCE = "In a run on record a skill ended otherwise than its declaration predicted (the planner's rows say which)."


def proposer(trigger: str = learning_cycle.REVIEW_TRIGGER, **more: Any) -> str:
    return learning_cycle.proposer_text(language="<i>", requirements=(), operations=OPERATIONS, records=("r1",), covered={"r1": "s"}, trigger=trigger, trials_left=4, allowance_tokens=1,
                                        quality=quality_principles.block((), 2), second=True, asking=quality_feedback.by_rule_text(), cases={"t": ["d51"]}, expectations=True, **more)


def test_the_proposer_reads_a_missed_prediction_as_what_it_is_and_a_skills_discrepancy_as_what_it_is():
    # The user: "Reserve 'a skill ended otherwise than its declaration predicted' for an actual discrepancy between a skill's predicted effect
    # and the execution evidence. If both happened, report both."
    lines = learning_cycle.prediction_lines(results(ONE_MORE))
    block = learning_cycle.PREDICTIONS_TOLD + "\n".join(lines)
    plain, told = proposer(), proposer(predictions=lines)

    assert told == plain.replace(cycle_three.REVIEW_OLD, cycle_three.REVIEW_OLD + block) and told != plain                # the block after the reason of the call, and nothing else
    assert told.index(block) < told.index(learning_cycle.PROPOSER_LATITUDE) < told.index("## What you are given")
    assert "what was predicted, at which start, and what was measured" in learning_cycle.PREDICTIONS_TOLD
    assert "not what a\nskill's declaration predicts of a step, and none of them is the reason you are called" in learning_cycle.PREDICTIONS_TOLD
    assert SKILL_SENTENCE not in told and "ended otherwise than its declaration predicted" not in block
    assert max(len(line) for line in learning_cycle.PREDICTIONS_TOLD.splitlines()) <= 120
    # The review of a success as the third version and later tell it, with the other facts of the records before the predictions.
    reviewed = cycle_three.proposer_text(told, also=["untested_assumption"])
    assert reviewed.index(cycle_three.REVIEW_FIRST) < reviewed.index(cycle_three.REVIEW_ALSO) < reviewed.index(block) < reviewed.index("## What you are given")
    # A skill that ended otherwise than predicted is what such a session is called on; a prediction that was missed beside it is told beside it.
    both = proposer("contradicted_prediction", predictions=lines)
    assert SKILL_SENTENCE + block in both
    assert SKILL_SENTENCE in proposer("contradicted_prediction") and learning_cycle.PREDICTIONS_TOLD not in proposer("contradicted_prediction")
    # Nothing to report: the text is what a cycle of an earlier version reads, to the byte.
    assert proposer(predictions=()) == plain and proposer(predictions=learning_cycle.prediction_lines(results(D51_SAME))) == plain
    with pytest.raises(ValueError, match="of a task's own"):
        learning_cycle.proposer_text(language="<i>", requirements=(), operations=OPERATIONS, records=("r1",), covered={"r1": "s"}, trigger="curator_request", trials_left=4, allowance_tokens=1, predictions=lines,
                                     request={"skill": "place", "question": "?", "explanations": ["a", "b"], "prediction": "p", "would_change": "w"})


# ---------------------------------------------------------------------------------- the texts
FROZEN_0_46_1 = {       # the digests of the Actor's texts as the frozen copy of framework 0.46.1 gives them: a new task, a revision, an adaptation, a revision after the first program
    1: ("c0adbfd69e0749a4df6ecb3a79eac0d47e0ce3940e5fff2423c19e2b8d3ba30d", "48f6e44de9fa235371661d6520fb2446f1b2733cf9d918f9a18d4d4de4663dbb", None, None),
    2: ("3f80ca8523e272d503dd2f9bfde99b51798413dbb8bb46d0c602cb60f873ccfd", "5051b7af584ef7ac023de6c6be87c5ce32c046ed279be59c6ecaf3e0500631a6", "b3ec7b8255d1da3470bb3796b784c891f91cf889aaa0eecf2072fe8885a3f157", None),
    3: ("3f80ca8523e272d503dd2f9bfde99b51798413dbb8bb46d0c602cb60f873ccfd", "1a940cc3fa5f06ddd48559483fb624c9db80fd760b57bc96197d2276cf315fc2", "141a2b9029a7b13da4d84b650f118fc94b9833f590416b21a2badbc45a05cb10", None),
    4: ("cf5e4bcbad3a1d6572101b1283ac4b89eb0d97575ebc0ba82eebc3ce02efcfd7", "6d04d868d75b1f8aee42b21ad56fdc95fa4a8b016b51f3247699004d3b651bd8", "425c1f8f1bc7f0ae41c019ec9a75672d526ebad913ff30ac26e3e82055e620af", None),
    5: ("0c8d711f06b0fde2d2de0657127442f948f8a33e75aae1a6cdb7e5810473e14e", "f3ad8d62bab28eb89c78b936a2456ea37d9644c0f7cd0ead1d5414c4bef90491", "90c3005560645b7782db1109ca2f669c873b8da7aca6134179dfa3611c92a76d", None),
    6: ("0c8d711f06b0fde2d2de0657127442f948f8a33e75aae1a6cdb7e5810473e14e", "19f573cf62917d21e8f791723ac81eec61ad55f882e4144bdc23fe0c400cdd72", "4580e8a0db5e860d4fe330c20a3c1aae8e6b5d4ddc28622112e291943ffcf2dd", None),
    7: ("d3e07b73430b757b4886c4272791de2e69997466f2c8b424a2bfaf136c510fa1", "2abe748c6ee1a9c5a351c89345be51917fb055cac87f52120d58c30bd34a3abb", "56b0a6f0f5d5a6a199e81cd1413f69af5c0c7772660e04c86553d5c34c9bd978", None),
    8: ("5423d36a9e3aa3d3c6ac74adf9c3e9527183fd58f2aecd32081469cb46898203", "e80e95ce5cc5eff473b13fc663493abfdb4ac41c5ddda17d7019240c415f39bd", "c8e7c0205b67a7671188d9a9b6041b37acd9794b01724b4c4f7fd2513cb33054", "9cab400adc41a3f79ba72c27b15648b4b56318c318af00dcdf0b797a0c8e9e4c"),
    9: ("5423d36a9e3aa3d3c6ac74adf9c3e9527183fd58f2aecd32081469cb46898203", "e80e95ce5cc5eff473b13fc663493abfdb4ac41c5ddda17d7019240c415f39bd", "c8e7c0205b67a7671188d9a9b6041b37acd9794b01724b4c4f7fd2513cb33054", "9cab400adc41a3f79ba72c27b15648b4b56318c318af00dcdf0b797a0c8e9e4c"),
}
KEYS = ("new_task_text_sha256", "revision_text_sha256", "adaptation_text_sha256", "challenge_revision_text_sha256")
OLD_SENTENCE = "An\n  expectation that applies to some starts is tested only by a pair of runs in which that measure differs"


def test_the_texts_of_the_versions_before_10_are_what_framework_0_46_1_gives():
    assert sorted(FROZEN_0_46_1) == list(range(1, 10))
    for version, digests in FROZEN_0_46_1.items():
        record = transfer_round.actor_harness(version)
        assert tuple(record.get(key) for key in KEYS) == digests, version


def test_version_10_changes_the_text_of_a_revision_and_no_other():
    assert transfer_round.ACTOR_HARNESS_VERSIONS[-1] == 10 and transfer_round.PRINCIPLES_OF_HARNESS[10] == transfer_round.PRINCIPLES_OF_HARNESS[9] and transfer_round.NEUTRAL_OF_HARNESS[10] == transfer_round.NEUTRAL_OF_HARNESS[9]
    ninth, tenth = transfer_round.actor_harness(9), transfer_round.actor_harness(10)

    assert tenth["new_task_text_sha256"] == ninth["new_task_text_sha256"] and tenth["adaptation_text_sha256"] == ninth["adaptation_text_sha256"]
    assert tenth["revision_text_sha256"] != ninth["revision_text_sha256"] and tenth["challenge_revision_text_sha256"] != ninth["challenge_revision_text_sha256"]
    assert set(tenth) - set(ninth) == {"named_starts"}
    assert tenth["named_starts"] == {"file": "retest.md", "given_to": ["a revision"], "unverified": UNVERIFIED,
                                     "file_text_sha256": hashlib.sha256(transfer_round.retest_text({"<start>": ["<run>"], "<look>": []}).encode("utf-8")).hexdigest(),
                                     # the words a start of an expectation is read by, and what becomes of a prediction the runs do not show
                                     "at_a_start": ["as_expected", "not_as_expected", "untested"], "tolerance": None,
                                     "a_prediction_the_runs_do_not_show_or_could_not_test": "reported to the session that reviews the result; no trigger, no question, no run"}
    assert transfer_round.RETEST_FILE == learning_cycle.RETEST_FILE == "retest.md"
    with pytest.raises(ValueError, match="versions"):
        transfer_round.actor_harness(11)


def test_the_text_of_version_10_tells_the_form_and_the_rule_and_names_the_file():
    values = dict(language="x", limits={"step_budget": 1, "settle_steps": 1, "wall_clock_s": 1.0}, looks={"d51": ("rgb.png",)}, earlier_runs=("d51-0002",), runs=1, allowance_tokens=1, repair_sessions=1, development=True,
                  expectations=True, pairs=True, fifth=True)
    before, after = transfer_round.second_text(**values), transfer_round.second_text(**values, named_starts=True)

    assert OLD_SENTENCE in before and "retest.md" not in before and '"starts"' not in before
    assert OLD_SENTENCE not in after
    assert "989" not in after and "990" not in after
    for sentence in (
        '"condition": with "some_starts", which starts, in words, "starts": with "some_starts", the names\n  of those starts as `retest.md` lists them}`.',
        "An\n  expectation that names starts is read at each start it names, by the two runs from that start, and at no other\n  start.",
        "At a start it is met when the two runs show the direction, not met when they show otherwise, and untested\n  when the two runs are not both on record; what is found at one start stands whatever another shows.",
        "An\n  expectation of `same` at some starts names its starts: a start it does not name shows nothing of it.",
        # The user: "keep `same` exact and record the actual counts". The text says it without an example of counts: the user's example
        # (989 and 990) is in the checks of the host and in no text a role reads ("Keep these examples host-side").
        "`same` is\n  exact: a count one more or one less than the count before your change is not the same, and both go on record.",
        'An\n  expectation of `fewer` or `more` at some starts that names none (`"starts": []`) is tested only by a pair of runs\n  in which that measure differs: when no such pair is on record, the condition you name is what remains to be\n  tested.',
        # The user: "Let the Actor choose a prediction that tests its diagnosis. ... It need not predict identical episode length."
        "Choose the expectations that test your diagnosis: what your change was made to alter, and what it must leave as\n  it was.",
        "Of a start your change should leave alone you need not predict that the episode keeps its length.",
        "Every\n  run of what you hand over is read in any case for whether the task was completed at its end and for what the\n  evaluator answers about the two principles, and its record shows each step that ended otherwise than its skill's\n  declaration predicts;",
        "an expectation of `execution_attempts` `same` at that start says that it takes as many attempts\n  as before.",
        "- `retest.md`: the starts from which what you hand over is run again beside the code before your change, each under\n  the name `pairs.md` gives a start, with the runs of `evidence/` that began from it.\n",
    ):
        assert sentence in after, sentence
    assert max(len(line) for line in after.split("## What you expect of your changes")[1].split("- `decisions`")[0].splitlines() if "measure" not in line and "retest.md" not in line) <= 120
    # No tolerance is told, and nothing of what follows for another role.
    paragraph = after.split("## What you expect of your changes")[1].split("- `questions`:")[0]
    assert not any(word in paragraph for word in ("tolerance", "within", "Proposer", "trigger", "question"))
    # Nothing else of the text differs: the paragraph and the one line of the list.
    assert after.split("## What you expect of your changes")[0].replace(transfer_round.RETEST_BULLET, "") == before.split("## What you expect of your changes")[0]
    assert after.split("- `questions`:")[1] == before.split("- `questions`:")[1]
    with pytest.raises(ValueError, match="names the starts"):
        transfer_round.second_text(**{**values, "expectations": False}, named_starts=True)


def test_the_file_lists_each_start_with_the_runs_that_began_from_it():
    text = transfer_round.retest_text({"d52": ["d52-0002", "d52-0002-before"], "c01": ["c01"]})

    assert text.startswith("# The starts your change is run from\n\nWhen what you hand over changes the code that runs, the host runs it once from each start below, and the code before\nyour change from the same start where no run of it is on record.")
    assert "| start | runs of `evidence/` that began from it |\n|---|---|\n| `c01` | `c01` |\n| `d52` | `d52-0002`, `d52-0002-before` |\n" in text
    assert "Only starts you were given a run from or a\nlook at are listed, and a start that is not listed cannot be named." in text
    # A start the session has the look at and no run from is told with the look.
    assert "| `d51` | none of those you are given; `observation/d51/` is the look at it |" in transfer_round.retest_text({"d51": [], "c01": ["c01"]})
    assert "No start you were given a run from or a look at is one your change is run from: an expectation can name no start." in transfer_round.retest_text({}) and "|---|" not in transfer_round.retest_text({})
    # Nothing in the file says what a run showed: the names and nothing else.
    assert not any(word in text for word in ("completed", "met", "violated", "control steps"))


def test_a_revision_of_version_10_is_given_the_file_and_no_other_session_is():
    second = {"development": True, "expectations": True, "evidence": {"d51-0078": "a record", "c01": "a record"}, "looks": {"d51": "a look", "c01": "a look"}, "retest": {"d51": ["d51-0078"], "c01": ["c01"]}}

    assert transfer_round.retest_given(second, actor_harness=10, method="friday") == transfer_round.retest_text(second["retest"])
    assert transfer_round.retest_given({key: value for key, value in second.items() if key != "retest"}, actor_harness=10, method="friday") is None
    assert transfer_round.retest_given(None, actor_harness=10, method="friday") is None
    for wrong, match in (({"actor_harness": 9}, "version 10"), ({"method": "aspire"}, "version 10"), ({"second": {**second, "adaptation": "adapt the part"}}, "version 10"),
                         ({"second": {**second, "expectations": False}}, "version 10"), ({"second": {**second, "retest": {"d51": ["d59-0078"]}}}, "a run the session is given"),
                         ({"second": {**second, "retest": {"d53": []}}}, "a run the session is given"), ({"second": {**second, "retest": {"d51": "d51-0078"}}}, "a run the session is given")):
        arguments = {"second": second, "actor_harness": 10, "method": "friday", **wrong}
        with pytest.raises(ValueError, match=match):
            transfer_round.retest_given(arguments["second"], actor_harness=arguments["actor_harness"], method=arguments["method"])
    # A start the session has the look at under its own name is listed without a run.
    assert "`observation/d51/` is the look at it" in transfer_round.retest_given({**second, "retest": {"d51": [], "c01": ["c01"]}}, actor_harness=10, method="friday")


# ---------------------------------------------------------------------------------- the driver
class Driver(Host):
    """The stand-in host of the fifth version with the registered starts a revision is run from."""

    def reg(self) -> dict[str, Any]:
        return {**super().reg(), "revision_tests": {"plain_starts": ["d51"]}, "actor_harness": self.terms_of.get("actor_harness", 10)}

    def __init__(self, **more: Any) -> None:
        self.terms_of = {key: more.pop(key) for key in ("actor_harness",) if key in more}
        super().__init__(**more)

    def reg_cases(self) -> dict[str, Any]:
        return {"t1": {"d51": {"cases": "dev"}, "d52": {"cases": "dev"}, "d53": {"cases": "dev"}}}

    def traces(self, state: Any, runs: Any = None) -> dict[str, Any]:
        return {run: trace() for run in (runs if runs is not None else state["runs"])}


def run(session: str, case: str, *, kind: str = "baseline", cases: str = "dev", handed_case: str | None = None) -> dict[str, Any]:
    return {"task": "t1", "session": session, "package": "p-L0", "cases": cases, "case": case, "valid": True, "kind": kind, "handed_case": handed_case,
            "handed_as": (handed_case or case) if kind == "trial" else f"{handed_case or case}-{session}"}


def cycle_state() -> dict[str, Any]:
    """The first program (0078) has run from its first start d51, from the scene of one trial (c01) and from the ordinary start d53; the trial's run is what the Actor has not seen."""
    runs = {"p-d51-0078": run("0078", "d51"), "p-c01-0078": run("0078", "s-c01", kind="trial", cases="p-0101", handed_case="c01"), "p-d53-0078": run("0078", "d53", kind="ordinary")}
    state = {"part": "0078", "parts_before": [], "published": "L0", "packages": {"L0": "p-L0"}, "runs": runs, "run_order": list(runs), "unseen": ["p-c01-0078"], "pass_trials": ["c01"],
             "trials": {"c01": {"task": "t1", "cases": "p-0101", "case": "s-c01", "name": "blocked", "kind": "case", "proposer": "0101"}}}
    return state


def test_the_starts_told_before_a_revision_are_the_starts_its_retest_is_planned_from():
    host, state = Driver(), cycle_state()
    host.five_book(state)["ordinary"] = {"start": "d53", "program": "0078", "run": "p-d53-0078", "judged": True, "signs": []}
    handed = ["p-d51-0078", "p-c01-0078"]
    before = copy.deepcopy(state)

    planned = host.retest_planned(state, handed, five=None)
    assert planned == [("c01", "p-0101", "s-c01"), ("d51", "dev", "d51"), ("d53", "dev", "d53")]
    assert state == before and host.logged == []                                  # telling is no step: nothing is written
    # What the take plans, with the state as the take has it, is the same list.
    taken = copy.deepcopy(state)
    taken["parts_before"], taken["part"] = ["0078"], "0079"
    opened = {"handed_runs": handed, "five": None, "session": "0079", "package": "p-L0"}
    tests = host.ordinary_retest(taken, "0079", opened, host.five_tests(taken, opened, host.plain_tests(taken), parent="0078"), parent="0078")
    assert tests == planned and host.logged[-1]["step"] == "ordinary_rerun_planned"
    # The starts a session can name are those it was given a run from, each with those runs.
    names = {"p-d51-0078": "d51-0078", "p-c01-0078": "c01"}
    assert host.retest_listed(state, planned, names) == {"c01": ["c01"], "d51": ["d51-0078"]}      # no run from d53 was handed: it is not listed
    # A start the session is given the look at under its own name is listed without a run; the ordinary start, which it has nothing from, is not.
    assert host.retest_listed(state, planned, {"p-c01-0078": "c01"}, ["d51", "c01"]) == {"c01": ["c01"], "d51": []}
    assert host.retest_listed(state, planned, {"p-c01-0078": "c01", "p-d53-0078": "d53-0078"}, ["d51", "d53-0078"]) == {"c01": ["c01"], "d51": [], "d53": ["d53-0078"]}
    # When the registered number of further runs from the ordinary start is used, that start is not planned and not told.
    used = copy.deepcopy(state)
    used["pilot"]["ordinary"]["reruns"] = [{"program": "0077"}, {"program": "0078"}]
    assert host.retest_planned(used, [*handed, "p-d53-0078"], five=None) == [("c01", "p-0101", "s-c01"), ("d51", "dev", "d51")]


def retest_state() -> dict[str, Any]:
    """After the retest of the revision 0079 of the program 0078: from d51 both ran; from d53 the run of the revision was not valid, nor was the one made again; from the scene of the trial c01 both ran."""
    runs = {"p-d51-0078": run("0078", "d51"), "p-c01-0078": run("0078", "s-c01", kind="trial", cases="p-0101", handed_case="c01"), "p-d53-0078": run("0078", "d53", kind="ordinary"),
            "p-d51-0079": run("0079", "d51", kind="test", handed_case="d51"), "p-c01-0079": run("0079", "s-c01", kind="test", cases="p-0101", handed_case="c01"),
            "p-d53-0079": {**run("0079", "d53", kind="test", handed_case="d53"), "valid": False}, "p-d53-0079-r2": {**run("0079", "d53", kind="test", handed_case="d53"), "valid": False}}
    return {"part": "0079", "parts_before": ["0078"], "published": "L0", "packages": {"L0": "p-L0"}, "runs": runs, "run_order": list(runs),
            "quality": {"answers": {"p-d51-0078": dict(MET), "p-d51-0079": dict(MET), "p-c01-0078": {"1": "met", "2": "violated"}, "p-c01-0079": dict(MET)}}}


def test_the_host_tells_which_run_of_a_start_is_missing_and_what_the_records_hold_beside_a_pair():
    host, state = Driver(signs={"p-c01-0079": ["a_step_ended_otherwise_than_predicted"]}), retest_state()
    before = copy.deepcopy(state)

    sides = host.retest_sides(state)
    assert sides == {"d51": {"original": "p-d51-0078", "revised": "p-d51-0079"}, "c01": {"original": "p-c01-0078", "revised": "p-c01-0079"},
                     "d53": {"original": "p-d53-0078", "revised": None, "not_valid": {"revised": ["p-d53-0079", "p-d53-0079-r2"]}}}
    # The other side: the run of the code before the change was not valid, and the run of the revision is on record.
    other = copy.deepcopy(state)
    other["runs"]["p-d51-0078"]["valid"] = False
    assert host.retest_sides(other)["d51"] == {"original": None, "revised": "p-d51-0079", "not_valid": {"original": ["p-d51-0078"]}}
    # What the records hold beside the measures of a pair: the signs of the run of the changed code by the rule every run is read by, and the answers on record for the two.
    pairs = [pair("d51", 989, 990), pair("c01", 800, 800)]
    for told, (original, revised) in zip(pairs, (("p-d51-0078", "p-d51-0079"), ("p-c01-0078", "p-c01-0079"))):
        told.update(parent=original, revised=revised)
    with_more = host.pairs_beside(state, pairs)
    assert [(told["signs"], told["answers"]) for told in with_more] == [([], [MET, MET]), (["a_step_ended_otherwise_than_predicted"], [{"1": "met", "2": "violated"}, MET])]
    assert "signs" not in pairs[0] and state == before and host.logged == []                 # the pairs a role reads side by side are what they were, and nothing is written
    # Read with them: the finding at d51 with its counts, d53 untested with the side that is missing, in one result.
    read_ = learning_cycle.expectation_results({"expectations": [expects(starts=["d51", "d53"])], "questions": []}, with_more, named=True, sides=sides)
    assert (read_[0]["status"], read_[0]["otherwise"], read_[0]["unmatched"]) == ("not_as_expected", ["d51"], ["d53"])
    assert read_[0]["at"][0]["signs"] == [] and read_[0]["at"][1] == {"start": "d53", "reading": "untested", "missing": ["revised"], "original": "p-d53-0078", "revised": None, "not_valid": {"revised": ["p-d53-0079", "p-d53-0079-r2"]}}


def test_the_proposers_file_tells_each_start_of_an_expectation_with_its_counts():
    host = Driver()
    sides = {"d52": {"original": "d52-before", "revised": None}}
    state = {"expectations": learning_cycle.expectation_results({"expectations": [expects(starts=["d51", "d52"])], "questions": []}, [pair("d51", 700, 700), pair("d53", 500, 500)], named=True, sides=sides), "questions": []}
    text = Core.expectations_text(host, state)

    assert ("- skill `place`: the approach is lowered where the first side is blocked Expected: `control_steps` same, at the starts `d51`, `d52` (the start at which the first side is free). "
            f"The matched runs: `{UNVERIFIED}`.\n"
            "  - Measured at `d51`: 700 with the code before the change (`d51-before`) and 700 with the changed code (`d51-after`), the same: as predicted.\n"
            "  - Untested at `d52`: of the two runs from that start, the run of the code before the change is `d52-before`; the run of the changed code is not on record.\n") in text
    against = {"expectations": learning_cycle.expectation_results({"expectations": [expects()], "questions": []}, ONE_MORE, named=True), "questions": []}
    assert f"The matched runs: `not_as_expected`.\n  - {MEASURED_989} {BESIDE_989}\n" in Core.expectations_text(host, against)
    every = {"expectations": learning_cycle.expectation_results({"expectations": [expects(applies="every_start", starts=None, condition=None)], "questions": []}, D51_SAME, named=True), "questions": []}
    assert ("Expected: `control_steps` same, at every start. The matched runs: `not_as_expected`.\n  - Measured at `d51`: 700 with the code before the change (`d51-before`) and 700 with the changed code (`d51-after`), the same: as predicted.\n"
            f"  - Measured at `d52`: 760 with the code before the change (`d52-before`) and 820 with the changed code (`d52-after`), 60 more: not as predicted. {PLAIN_BESIDE}\n") in Core.expectations_text(host, every)
    # A reading without names is told as it was.
    plain = {"expectations": learning_cycle.expectation_results({"expectations": [expects()], "questions": []}, D51_SAME), "questions": []}
    assert Core.expectations_text(host, plain).endswith("Expected: `control_steps` same, at some starts (the start at which the first side is free). The matched runs: `not_as_expected` (starts d52).\n")


def test_the_curators_history_tells_each_start_of_an_expectation_and_a_reading_of_an_earlier_version_as_it_was():
    partly = learning_cycle.expectation_results({"expectations": [expects(starts=["d51", "d52"])], "questions": []}, [pair("d51", 989, 990)], named=True, sides={"d52": {"original": "d52-before", "revised": None}})[0]
    assert history.expectation_line(partly) == (
        "  - It expected of `place`: `control_steps` same (at the starts d51, d52); the matched runs: `not_as_expected`. "
        "Measured at `d51`: 989 with the code before the change (`d51-before`) and 990 with the changed code (`d51-after`), 1 more: not as predicted. "
        "Untested at `d52`: of the two runs from that start, the run of the code before the change is `d52-before`; the run of the changed code is not on record.")
    earlier = learning_cycle.expectation_results({"expectations": [expects()], "questions": []}, D51_SAME)[0]
    assert history.expectation_line(earlier) == "  - It expected of `place`: `control_steps` same (some_starts); the matched runs: `not_as_expected`."


# ---------------------------------------------------------------------------------- the term of a sequence
def test_a_sequence_of_the_fifth_version_registers_version_9_or_10_of_the_actors_harness_and_9_without_the_term():
    from friday_agent import sequence

    assert sequence.actor_harness_term({}, 5) == 9 and sequence.actor_harness_term({}, 4) == 8          # what a sequence registered before 0.47.0
    assert sequence.actor_harness_term({"actor_harness": 10}, 5) == 10
    assert sequence.actor_harness_term({"actor_harness": 9}, 5) == 9
    for registered, harness in (({"actor_harness": 10}, 4), ({"actor_harness": 8}, 5), ({"actor_harness": 11}, 5), ({"actor_harness": 9}, 4)):
        with pytest.raises(sequence.Refused, match="version 9 of the Actor's harness or with version 10"):
            sequence.actor_harness_term(registered, harness)
