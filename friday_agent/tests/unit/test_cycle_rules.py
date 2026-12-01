"""The rules framework 0.31.0 adds to a learning cycle (the user's decision of 2026-11-26, PROJECT.md D72): matched runs
side by side, what a revision is expected to change and what opens a second pass, a proposal that tells its
explanations apart, records that show what the Curator said they show, claims of scope, the skills of the tasks' own,
and a publication rule that does not decide on nothing."""

from __future__ import annotations

import json

from friday_agent import learning_cycle, library
from friday_agent.learning_cycle import Operations
from test_library import package
from test_shared_round import _shared_entry

OPERATIONS = Operations(starts=("d1", "d2"), movable=("wine bottle", "cream cheese"), references=("bowl", "plate", "wine bottle", "cream cheese"))


def digest(*, candidates, evaluations, solver, steps=670, attempts=1, plans=(("put_bowl_on_plate",),), executed=(("put_bowl_on_plate", "as_predicted", 660),)):
    return {
        "planner_end": {"counters": {"candidates": candidates, "condition_evaluations": evaluations, "solver_calls_planning": solver, "execution_attempts": attempts}},
        "end": {"control_steps": steps}, "plans": [list(plan) for plan in plans],
        "steps": [{"skill": skill, "judgement": judgement, "at_step": at} for skill, judgement, at in executed],
    }


def matched(start, before, after):
    pair = learning_cycle.pair_of(learning_cycle.run_measures(before), learning_cycle.run_measures(after))
    return {**pair, "start": start, "parent": f"{start}-before", "revised": f"{start}-after", "completed": [True, True]}


# the shape of round 23's two matched development pairs: the same execution, less search
LESS_SEARCH = [
    matched("d1", digest(candidates=3, evaluations=15, solver=6), digest(candidates=1, evaluations=5, solver=2)),
    matched("d01", digest(candidates=50, evaluations=626, solver=24, steps=1720), digest(candidates=22, evaluations=246, solver=14, steps=1720)),
]


def expectations(*items, questions=()):
    return {"expectations": list(items), "questions": list(questions)}


def expects(**changes):
    told = {"skill": "put_bowl_on_plate", "what": "one candidate binding is offered instead of all", "measure": "solver_calls_planning", "direction": "fewer", "applies": "every_start"}
    told.update(changes)
    return told


def trace(task="bowl", part="0031", *, completed=True, contradicted=False, implementation="i1", **skills):
    entries = {}
    for name, (available, selected, executed, verified) in skills.items():
        entries[name] = {"available": available, "registered": available, "selected": selected, "executed": executed, "done": executed, "verified": verified}
    return {"task": task, "part": part, "skills": entries, "completed": completed, "contradicted": contradicted, "implementations": {name: implementation for name, entry in entries.items() if entry["available"]}}


# ---------------------------------------------------------------------------------- matched runs side by side
def test_two_matched_runs_are_put_side_by_side_from_their_public_digests():
    pair = LESS_SEARCH[1]

    assert pair["candidates"] == [50, 22] and pair["solver_calls_planning"] == [24, 14] and pair["control_steps"] == [1720, 1720]
    assert pair["same_execution"] and pair["same_plans"]
    assert pair["differs"] == ["candidates", "condition_evaluations", "solver_calls_planning"]
    text = learning_cycle.pairs_text(LESS_SEARCH)
    assert "| `d01` | `d01-before` and `d01-after` | yes and yes | 50 and 22 | 626 and 246 | 24 and 14 | 1 and 1 | 1,720 and 1,720 | the same | the same |" in text
    assert "No matched runs are on record." in learning_cycle.pairs_text([])


def test_a_run_that_executes_otherwise_is_not_the_same_execution():
    slower = matched("r1", digest(candidates=3, evaluations=15, solver=6, steps=750, attempts=2), digest(candidates=1, evaluations=5, solver=2, steps=480))

    assert not slower["same_execution"] and "control_steps" in slower["differs"] and "execution_attempts" in slower["differs"]


# ---------------------------------------------------------------------------------- what a revision is expected to change
def test_an_actor_says_what_it_expects_of_every_skill_it_changed():
    assert learning_cycle.expectation_refusals(expectations(expects()), revised_skills=["put_bowl_on_plate"]) == []
    assert learning_cycle.expectation_refusals(expectations(), revised_skills=[]) == []

    missing = learning_cycle.expectation_refusals(expectations(), revised_skills=["put_bowl_on_plate"])
    assert missing == ["`expectations.json`: the revision added or changed the skill `put_bowl_on_plate`, and no expectation names it"]
    wrong = learning_cycle.expectation_refusals(expectations(expects(measure="speed", direction="better", applies="some_starts")), revised_skills=["put_bowl_on_plate"])
    assert len(wrong) == 3 and all(text.startswith("expectation 1: ") for text in wrong)
    assert any("`condition` says which starts" in text for text in learning_cycle.expectation_refusals(expectations(expects(applies="some_starts")), revised_skills=[]))
    assert learning_cycle.expectation_refusals(expectations(expects(), questions=[{"question": "Is side 0 ever needed?"}]), revised_skills=[])[0].endswith("empty when the records leave none")
    assert learning_cycle.expectation_refusals([], revised_skills=[]) == ["`expectations.json` is one JSON object with `expectations` and `questions`"]


def test_identical_execution_with_less_search_answers_an_expectation_of_cost_and_leaves_a_condition_no_run_met():
    told = learning_cycle.expectation_results(
        expectations(
            expects(),
            expects(what="side 135 is tried before 270 and 0", measure="control_steps", applies="some_starts", condition="starts where sides 180 and 90 are both blocked or unreachable"),
            expects(what="the same plan is found", measure="control_steps", direction="same"),
        ),
        LESS_SEARCH,
    )

    assert [item["status"] for item in told] == ["as_expected", "condition_not_met_by_any_run", "as_expected"]
    assert told[0]["starts"] == ["d1", "d01"] and told[1]["starts"] == []


def test_an_expectation_the_matched_runs_do_not_show_is_told_as_such():
    more_search = [matched("d1", digest(candidates=3, evaluations=15, solver=6), digest(candidates=4, evaluations=20, solver=8))]

    assert learning_cycle.expectation_results(expectations(expects()), more_search)[0]["status"] == "not_as_expected"
    assert learning_cycle.expectation_results(expectations(expects()), [])[0]["status"] == "no_matched_run"
    met = [*LESS_SEARCH, matched("r1", digest(candidates=3, evaluations=15, solver=6, steps=750), digest(candidates=1, evaluations=5, solver=2, steps=480))]
    exercised = learning_cycle.expectation_results(expectations(expects(measure="control_steps", applies="some_starts", condition="a blocked first side")), met)[0]
    assert exercised["status"] == "as_expected" and exercised["starts"] == ["r1"]


def test_a_second_pass_opens_on_a_condition_no_run_met_and_not_on_less_search_alone():
    traces = {"t1": trace(put_bowl_on_plate=(False, 1, 1, 1)), "t2": trace(put_bowl_on_plate=(False, 1, 1, 1))}
    common = dict(traces=traces, runs_of_current_code=["t1", "t2"], notes="A5: a place exists in every start", second_pass=True, revised_skills=["put_bowl_on_plate"])
    answered = learning_cycle.expectation_results(expectations(expects()), LESS_SEARCH)
    open_condition = learning_cycle.expectation_results(expectations(expects(measure="control_steps", applies="some_starts", condition="sides 180 and 90 blocked")), LESS_SEARCH)

    assert learning_cycle.proposer_triggers(**common, expectations=answered) == {}
    found = learning_cycle.proposer_triggers(**common, expectations=open_condition)
    assert list(found) == ["untested_assumption"] and "sides 180 and 90 blocked" in found["untested_assumption"][0]
    contradicted = learning_cycle.proposer_triggers(**common, expectations=[{"status": "not_as_expected", "what": "fewer solver calls"}])
    assert list(contradicted) == ["contradicted_prediction"]
    asked = learning_cycle.proposer_triggers(**common, questions=["Is side 0 ever the only reachable side?"])
    assert asked == {"open_question": ["Is side 0 ever the only reachable side?"]}


# ---------------------------------------------------------------------------------- a proposal tells its explanations apart
def proposal(**changes):
    told = {
        "decision": "trial", "question": "Is the place fixed?", "evidence": [], "reason": "no run has the cheese near the plate",
        "explanations": ["the place is chosen from the free table", "the place is fixed relative to the plate"],
        "trials": [{"name": "cheese-in-the-way", "start": "d1", "kind": "case", "operations": [{"op": "set_beside", "thing": "cream cheese", "of": "plate", "offset_m": [0.0, 0.18]}]}],
        "expected": [
            {"trial": "cheese-in-the-way", "if": 1, "observable": "the bottle is set down at another place and stands"},
            {"trial": "cheese-in-the-way", "if": 2, "observable": "the bottle is set down against the cream cheese"},
        ],
    }
    told.update(changes)
    return told


def refusals(told, **options):
    return learning_cycle.proposal_refusals(told, **{"operations": OPERATIONS, "records": (), "trials_left": 4, **options})


def test_a_proposal_says_what_every_explanation_predicts_for_every_trial():
    assert refusals(proposal()) == []
    one = refusals(proposal(expected=[proposal()["expected"][0]]))
    assert one == ["`expected`: nothing says what explanation 2 predicts for trial `cheese-in-the-way`"]
    alike = [{**item, "observable": "The bottle  is set down"} for item in proposal()["expected"]]
    assert refusals(proposal(expected=alike)) == ["`expected`: every explanation predicts the same observable for every trial, so no trial would tell them apart"]
    assert "`expected` is a list of `{trial, if, observable}`" in refusals(proposal(expected=[{"trial": "cheese-in-the-way", "if": "either", "observable": "x"}]))[0]


def test_a_trial_can_name_a_case_of_the_catalog_and_a_name_can_be_forty_characters():
    from_the_catalog = proposal(trials=[{"name": "a" * 40, "case": {"task": "bowl", "case": "e2-z"}, "kind": "case"}], expected=[{"trial": "a" * 40, "if": 1, "observable": "x"}, {"trial": "a" * 40, "if": 2, "observable": "y"}])

    assert refusals(from_the_catalog, cases={"bowl": ["e2-z"]}) == []
    assert "a case of the catalog a trial of this session may name" in refusals(from_the_catalog, cases={"bowl": []})[0]
    assert "a case of the catalog a trial of this session may name" in refusals(from_the_catalog)[0]
    too_long = proposal(trials=[{**proposal()["trials"][0], "name": "a" * 41}], expected=[])
    assert "at most 40 characters" in refusals(too_long)[0]
    both = proposal(trials=[{**proposal()["trials"][0], "case": {"task": "bowl", "case": "e2-z"}}])
    assert any("not both" in text for text in refusals(both, cases={"bowl": ["e2-z"]}))


# ---------------------------------------------------------------------------------- records show what was said of them
TRACES = {
    "ok1": trace("drawer", relocate_bottle=(True, 1, 1, 1)),
    "ok2": trace("bottle", relocate_bottle=(True, 1, 1, 1)),
    "ended_as_declared": trace("drawer", relocate_bottle=(True, 1, 1, 0)),
    "idle": trace("bowl", relocate_bottle=(True, 0, 0, 0)),
    "other_code": trace("drawer", implementation="i0", relocate_bottle=(True, 1, 1, 1)),
}


def test_what_a_record_shows_of_a_skill_is_one_of_four_endings():
    endings = [learning_cycle.ending_of(TRACES[run]["skills"]["relocate_bottle"]) for run in ("ok1", "ended_as_declared", "idle")]

    assert endings == ["verified", "executed_not_verified", "not_selected"]
    assert learning_cycle.ending_of({"selected": 2, "executed": 0}) == "selected_not_executed" and learning_cycle.ending_of(None) == "not_selected"


def test_a_predicted_failure_ending_is_consistent_and_a_record_that_shows_otherwise_contradicts():
    def seen(records, shows):
        return learning_cycle.evidence_of("relocate_bottle", records, shows, identity="i1", traces=TRACES)

    assert seen(["ended_as_declared"], "executed_not_verified")["status"] == "consistent_with_the_records_named"
    told = seen(["ok1", "ended_as_declared", "other_code"], "verified")
    assert told["status"] == "contradicted_by_a_record_named"
    assert told["consistent"] == ["ok1"] and told["contradicting"] == [{"run": "ended_as_declared", "shows": "executed_not_verified"}] and told["another_implementation"] == ["other_code"]
    assert seen(["other_code"], "verified")["status"] == "not_supported_by_the_records_named"
    assert seen(["idle"], "not_selected")["status"] == "consistent_with_the_records_named"


def test_a_check_on_existing_evidence_is_routed_by_what_its_records_show_and_a_kept_library_is_run_alone():
    curation = {"checks": [
        {"id": "holds", "skill": "relocate_bottle", "route": "existing_evidence", "question": "q", "prediction": "p", "would_change": "w", "records": ["ok1", "ok2"], "shows": "verified", "behaviour_exercised": "b", "scope_supported": "s"},
        {"id": "said-wrong", "skill": "relocate_bottle", "route": "existing_evidence", "question": "q", "prediction": "p", "would_change": "w", "records": ["ended_as_declared"], "shows": "verified", "behaviour_exercised": "b", "scope_supported": "s"},
        {"id": "again", "skill": "relocate_bottle", "route": "evaluator", "question": "q", "prediction": "p", "would_change": "w", "purpose": "reproduce_failure", "cases": [{"task": "drawer", "case": "h1"}], "with_published": True},
        {"id": "ask", "skill": "relocate_bottle", "route": "proposer", "question": "q", "prediction": "p", "would_change": "w", "explanations": ["a", "b"]},
    ]}
    identity = {"relocate_bottle": "i1"}
    limits = {"runs": 8, "proposer_requests": 1, "sessions_after_this": 1}

    kept = {item["id"]: item for item in learning_cycle.route_checks(curation, candidate=identity, published=identity, traces=TRACES, limits=limits, retained=True)}
    assert kept["holds"]["status"] == "consistent_with_the_records_named" and kept["said-wrong"]["status"] == "contradicted_by_a_record_named"
    assert kept["again"]["runs"] == [{"task": "drawer", "case": "h1", "version": "published"}]
    assert kept["ask"]["status"] == "to_design"
    changed = {item["id"]: item for item in learning_cycle.route_checks(curation, candidate=identity, published=identity, traces=TRACES, limits=limits)}
    assert [run["version"] for run in changed["again"]["runs"]] == ["candidate", "published"]
    assert learning_cycle.check_refusals({"checks": [{key: value for key, value in curation["checks"][0].items() if key != "shows"}]}, skills=["relocate_bottle"], records=list(TRACES), cases={}) == [
        "check `holds`: `shows` says what the records named show of the skill, one of ['verified', 'executed_not_verified', 'selected_not_executed', 'not_selected']"
    ]


def test_what_comes_back_tells_a_run_that_is_not_valid_and_a_record_that_shows_otherwise():
    result = {
        "id": "again", "skill": "relocate_bottle", "route": "evaluator", "status": "run", "question": "q", "prediction": "p", "would_change": "w",
        "candidate": {"label": "shared-18", "snapshot_sha256": "0" * 64, "published": True},
        "runs": [
            {"name": "v1", "task": "drawer", "case": "h1", "scene": "s", "version": "published", "valid": False, "why_not_valid": "the run and the one made again were not valid; nothing of them is read"},
            {"name": "v2", "task": "drawer", "case": "h2", "scene": "s", "version": "published", "valid": True, "completed": True, "contradicted": False, "skill": {"selected": 1, "executed": 1, "verified": 1}},
        ],
    }
    evidence = {"id": "said-wrong", "skill": "relocate_bottle", "route": "existing_evidence", "question": "q", "prediction": "p", "would_change": "w", "candidate": {"label": "c"},
                **learning_cycle.evidence_of("relocate_bottle", ["ended_as_declared"], "verified", identity="i1", traces=TRACES)}

    text = learning_cycle.verification_text([result, evidence])
    assert "which is the published version, kept as it is." in text
    assert "| `v1` | drawer | `h1` | s | published | not valid: the run and the one made again were not valid; nothing of them is read | | | | |" in text
    assert "| `v2` | drawer | `h2` | s | published | yes | 1 | 1 | 1 | no |" in text
    assert "You said the records named show the skill as `verified`." in text and "`ended_as_declared` (`executed_not_verified`)" in text


# ---------------------------------------------------------------------------------- claims of scope
def scope(**changes):
    told = {"skill": "raise_arm", "restriction": "It applies when the arm is free; it ends as declared when the hand holds a thing.", "shows": "verified", "records": ["ok1"]}
    told.update(changes)
    return told


def test_a_claim_of_scope_is_written_into_the_package_where_a_later_session_reads_it(tmp_path):
    with_notes = package(tmp_path, "noted")
    model = json.loads((with_notes / "skill_model.json").read_text())
    model["notes"] = [{"scope_of": "raise_arm", "restriction": scope()["restriction"], "shows": "verified", "records": ["ok1"]}]
    (with_notes / "skill_model.json").write_text(json.dumps(model))
    plain = package(tmp_path, "plain")

    assert learning_cycle.scope_refusals([scope()], skills=["raise_arm"], records=["ok1"], package_dir=with_notes) == []
    assert "are not the same" in learning_cycle.scope_refusals([scope()], skills=["raise_arm"], records=["ok1"], package_dir=plain)[0]
    assert learning_cycle.scope_refusals([scope(shows="works", records=["nowhere"], skill="lower_arm")], skills=["raise_arm"], records=["ok1"], package_dir=None) == [
        "claim of scope 1: `skill` is a shared skill of the package",
        "claim of scope 1: `shows` is one of ['verified', 'executed_not_verified', 'selected_not_executed', 'not_selected']",
        "claim of scope 1: `records` names `nowhere`, which is no run you were given",
    ]
    # the notes are part of no entry: the same frozen implementation runs, and the packages differ
    assert library.implementations(with_notes) == library.implementations(plain) and library.same_code(with_notes, plain)
    assert library.snapshot_sha256(with_notes) != library.snapshot_sha256(plain)


def test_a_claim_of_scope_is_supported_when_every_record_it_cites_is_of_the_same_code_and_shows_what_it_says():
    def results(records, shows="verified"):
        return learning_cycle.scope_results([scope(skill="relocate_bottle", records=records, shows=shows)], implementations={"relocate_bottle": "i1"}, traces=TRACES)[0]

    assert results(["ok1", "ok2"])["supported"]
    assert results(["ended_as_declared"], shows="executed_not_verified")["supported"]
    assert not results(["ok1", "ended_as_declared"])["supported"]
    assert not results(["ok1", "other_code"])["supported"] and not results(["other_code"])["supported"]


def test_a_package_that_differs_in_its_claims_of_scope_alone_can_be_handed_over_as_a_narrowing(tmp_path):
    parent = package(tmp_path, "parent")
    candidate = package(tmp_path, "candidate")
    model = json.loads((candidate / "skill_model.json").read_text())
    model["notes"] = [{"scope_of": "raise_arm", "restriction": scope()["restriction"], "shows": "verified", "records": ["ok1"]}]
    (candidate / "skill_model.json").write_text(json.dumps(model))
    entry = {"skill": "raise_arm", "change": "narrowed", "supporting_records": ["ok1"], "expected_effect": "e", "tested_limits": "t", "scope": "s"}

    def refused(**changes):
        told = {"decision": "narrow", "summary": "s", "entries": [entry], "adaptations": [], "checks": [], "scopes": [scope()]}
        told.update(changes)
        return learning_cycle.curation_refusals(told, parent_dir=parent, candidate_dir=candidate, records=["ok1"], tasks=["bowl"], package_refusals=[])

    assert refused() == []
    assert refused(scopes=[]) == ["the claims of scope of `curation.json` and the list `notes` of `package/skill_model.json` are not the same: `notes` holds one object for each claim, `{scope_of, restriction, shows, records}`, and no other object with `scope_of`",
                                  "entry `raise_arm`: it is listed and is the published version's, unchanged"]
    assert learning_cycle.curation_refusals({"decision": "retain", "summary": "s", "entries": [], "adaptations": [], "checks": [], "scopes": [scope()]}, parent_dir=parent, candidate_dir=parent, records=["ok1"], tasks=["bowl"], package_refusals=[]) == [
        "`retain` leaves the library as it is: a claim of scope is a change of what the package says (`narrow`)"
    ]


# ---------------------------------------------------------------------------------- the skills of the tasks' own
LOCAL = {
    "b1": trace("bowl", "0028", put_bowl_on_plate=(False, 1, 1, 1), relocate_bottle=(True, 1, 1, 1)),
    "b2": trace("bowl", "0031", put_bowl_on_plate=(False, 1, 1, 1)),
    "d1": trace("drawer", "0025", grasp_handle=(False, 1, 1, 1), pull_drawer=(False, 1, 1, 0)),
}
for told in LOCAL.values():
    told["own_skill_library_functions"] = []


def test_a_skill_of_a_tasks_own_awaits_a_decision_until_one_is_on_record_and_again_on_new_evidence():
    listed = {(item["task"], item["skill"]): item for item in learning_cycle.local_skills(LOCAL)}

    assert sorted(listed) == [("bowl", "put_bowl_on_plate"), ("drawer", "grasp_handle"), ("drawer", "pull_drawer")]
    assert all(item["awaits"] == "not_considered" for item in listed.values())
    assert listed[("bowl", "put_bowl_on_plate")]["runs"] == ["b1", "b2"] and listed[("drawer", "pull_drawer")]["endings"] == {"executed_not_verified": ["d1"]}

    decided = {"bowl/put_bowl_on_plate": {"disposition": "keep_local", "session": "0032", "records": ["b1"], "endings": ["verified"], "parts": ["0028"]},
               "drawer/grasp_handle": {"disposition": "keep_local", "session": "0032", "records": ["d1"], "endings": ["verified"], "parts": ["0025"]}}
    again = {(item["task"], item["skill"]): item["awaits"] for item in learning_cycle.local_skills(LOCAL, decided)}
    assert again == {("bowl", "put_bowl_on_plate"): "new_evidence", ("drawer", "grasp_handle"): None, ("drawer", "pull_drawer"): "not_considered"}
    triggers = learning_cycle.curator_triggers(traces=LOCAL, revised_since_curation=[], shared=["relocate_bottle"], decisions=decided)
    assert triggers == {"task_skill_not_considered": ["drawer/pull_drawer"], "new_evidence_on_a_decision": ["bowl/put_bowl_on_plate"]}
    text = learning_cycle.local_skills_text(learning_cycle.local_skills(LOCAL, decided))
    assert "## task `bowl`, skill `put_bowl_on_plate`" in text and "its part was revised and has run" in text and "No decision about sharing it is on record." in text


def test_the_curator_is_told_every_trigger_that_holds_and_names_the_first():
    state = {
        "sessions_left": {"proposer": 0, "actor": 0, "curator": 1}, "trials_left": 0, "passes_left": 0, "tokens_left": 10, "reserve_tokens": 0, "estimates": {"curator": 1},
        "curator_triggers": learning_cycle.curator_triggers(traces=LOCAL, revised_since_curation=["bowl"], shared=["relocate_bottle"]),
    }

    step = learning_cycle.next_step(state)
    assert step["trigger"] == "local_revision_may_transfer" and list(step["triggers"]) == ["local_revision_may_transfer", "task_skill_not_considered"]
    text = learning_cycle.curator_text(
        version="L0", package_files=("README.md",), tasks={"bowl": {"language": "Put the bowl on the plate", "records": ["b1"], "earlier": []}}, trigger=step["trigger"], history=(), allowance_tokens=1,
        triggers=step["triggers"], local=[{"task": "bowl", "skill": "put_bowl_on_plate", "why": "it has been executed in runs on record, and no decision about sharing it is on record"}],
    )
    assert "This holds as well: A skill of a task's own has been executed" in text
    assert '"It may share a whole skill, a condition, a check, or a supported scope restriction, or keep the\nknowledge local."' in text
    assert "  - task `bowl`, skill `put_bowl_on_plate`: it has been executed" in text


def test_every_skill_that_awaits_a_decision_gets_one_and_sharing_changes_the_package():
    local = [{"task": "bowl", "skill": "put_bowl_on_plate"}, {"task": "drawer", "skill": "pull_drawer"}]

    def refused(considered, decision="template", entries=({"skill": "place_bowl"},), scoped=()):
        return learning_cycle.considered_refusals(considered, local=local, records=["b1", "d1"], decision=decision, entries=list(entries), scoped=set(scoped))

    keep = {"task": "drawer", "skill": "pull_drawer", "disposition": "keep_local", "why": "one layer, one cabinet", "records": ["d1"]}
    share = {"task": "bowl", "skill": "put_bowl_on_plate", "disposition": "share_skill", "why": "two tasks carry a bowl", "records": ["b1"], "entry": "place_bowl"}
    assert refused([keep, share]) == []
    assert refused([keep]) == ["`considered` says for every skill that awaits a decision what becomes of it: task `bowl`, skill `put_bowl_on_plate` is missing"]
    assert refused([keep, share], decision="retain") == ["`considered`, task `bowl`, skill `put_bowl_on_plate`: to share something changes the package, and the decision is `retain`"]
    assert refused([keep, {**share, "entry": "nothing"}]) == ["`considered`, task `bowl`, skill `put_bowl_on_plate`: `entry` names the shared skill of `entries` the knowledge goes into"]
    assert refused([keep, {**share, "disposition": "share_scope", "entry": "relocate_bottle"}], scoped=["relocate_bottle"]) == []
    assert refused([keep, {**keep, "task": "bottle"}, share])[0].startswith("`considered`, task `bottle`, skill `pull_drawer`: it names, once, a skill that awaits a decision")
    assert refused([{**keep, "disposition": "ignore"}, share]) == [f"`considered`, task `drawer`, skill `pull_drawer`: `disposition` is one of {list(learning_cycle.DISPOSITIONS)}"]


# ---------------------------------------------------------------------------------- the publication rule decides on something
def pair(task="bowl", start="d1", parent=True, candidate=True, **more):
    return {"task": task, "start": start, "parent_ok": parent, "candidate_ok": candidate, **more}


def decide(**changes):
    told = dict(identical=False, static_refusals=[], acceptance=[pair()], regression=[pair("drawer", "one")], effects={"raise_arm": ["run"]})
    told.update(changes)
    return library.decide(**told)


def test_a_changed_package_is_not_published_on_nothing():
    assert decide()["decision"] == "publish"
    empty = decide(acceptance=[], regression=[], effects={})
    assert empty["decision"] == "keep_as_candidate" and empty["reasons"] == ["no comparison was run: a changed package is not published without its acceptance and regression runs"]
    assert library.decide(identical=True, static_refusals=[], acceptance=[], regression=[], effects={})["decision"] == "retain"


def test_a_required_comparison_that_is_missing_or_has_no_valid_side_keeps_the_package_a_candidate():
    required = [{"kind": "acceptance", "task": "bowl", "start": "d1"}, {"kind": "regression", "task": "drawer", "start": "one"}, {"kind": "regression", "task": "bottle", "start": "a"}]

    missing = decide(required=required)
    assert missing["decision"] == "keep_as_candidate" and missing["reasons"] == ["required comparison missing: regression, task bottle, start a"]
    assert decide(required=required[:2])["decision"] == "publish"
    no_parent = decide(acceptance=[pair(parent=None, candidate=False, parent_missing=True)])
    assert no_parent["decision"] == "keep_as_candidate" and no_parent["reasons"] == ["not run by the parent version (no valid run): task bowl, start d1"]
    # the parent version has no way to run the task (0.30.0's meaning of None, kept): told and not deciding
    assert decide(acceptance=[pair(parent=None, candidate=True)])["decision"] == "publish"
    assert decide(acceptance=[pair(candidate=None)])["reasons"] == ["not run: task bowl, start d1"]
    assert decide(acceptance=[pair(candidate=False)])["decision"] == "reject"


def test_a_package_that_changes_no_code_is_published_on_its_claims_of_scope_alone():
    assert decide(acceptance=[], regression=[], effects={}, documentation_only=True)["decision"] == "publish"
    unsupported = decide(acceptance=[], regression=[], effects={}, documentation_only=True, unsupported=["`raise_arm`: it holds for a free arm"])
    assert unsupported["decision"] == "keep_as_candidate" and unsupported["reasons"] == ["claim of scope not supported by the records it cites: `raise_arm`: it holds for a free arm"]
    assert decide(unsupported=["x"])["decision"] == "keep_as_candidate"


def test_the_same_code_is_told_from_changed_code_and_from_a_changed_entry(tmp_path):
    first = package(tmp_path, "a")
    entry = _shared_entry()
    entry["effects"][0]["tolerance"] = 0.5

    assert library.same_code(first, package(tmp_path, "b", readme="Other words.\n"))
    assert not library.same_code(first, package(tmp_path, "c", arm="A_NEW_CONSTANT = 3\n" + (first / "arm.py").read_text()))
    assert not library.same_code(first, package(tmp_path, "d", entries=[entry]))


# ---------------------------------------------------------------------------------- the frozen harness
def test_version_3_of_the_actors_harness_adds_the_expectations_and_the_matched_runs_to_a_revision_only():
    from friday_agent import transfer_round

    two, three = transfer_round.actor_harness(2), transfer_round.actor_harness(3)
    assert three["new_task_text_sha256"] == two["new_task_text_sha256"]
    assert three["revision_text_sha256"] != two["revision_text_sha256"] and three["adaptation_text_sha256"] != two["adaptation_text_sha256"]
    values = dict(language="x", limits={"step_budget": 1, "settle_steps": 1, "wall_clock_s": 1.0}, looks={"d1": ("rgb.png",)}, earlier_runs=("r1",), runs=1, allowance_tokens=1, repair_sessions=1, development=True)
    plain, asked = transfer_round.second_text(**values), transfer_round.second_text(**values, expectations=True, pairs=True)
    assert "expectations.json" not in plain and "pairs.md" not in plain
    assert "## What you expect of your changes" in asked and "- `pairs.md`: matched runs side by side" in asked
    assert str(list(learning_cycle.MEASURES)) in asked
