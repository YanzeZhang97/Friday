"""The provenance of shared knowledge in a study (:mod:`friday_agent.study`).

The user's decision of 2026-11-26 (PROJECT.md D73): "Record which role first proposed any shared knowledge, how
verification affected its scope, and whether a later task used it." And of 2026-11-27 16:00 (D77): "Please finish ...
the shared-knowledge provenance records before registration."

The record is compiled from the record of a learning cycle (one line for each thing that happened, with who chose)
and from what the runs of a later task show; it adds no judgement of its own. The cycles, sessions, skills and runs
of these tests are made up.
"""

from __future__ import annotations

import json

import pytest

from friday_agent import study


def line(index: int, step: str, chosen_by: str, **more) -> dict:
    return {"index": index, "time": 100.0 + index, "step": step, "chosen_by": chosen_by, "evidence": [], **more}


# A skill the Actor wrote for its task, a trial that bears on it, a Curator that shares it, a check, a narrowing, a release.
SHARED = [
    line(0, "cycle_opened", "host", library="L0", part=None),
    line(1, "actor_hand_over", "actor:9002", changed=["a new part"], declaration_changed=["lower_slowly", "open_wide"]),
    line(2, "proposal_accepted", "proposer:9003", decision="trial", question="Does lower_slowly still hold when the plate stands near the edge?", for_check=None),
    line(3, "trial_run", "proposer:9003", trial="t1", run="r1", valid=True, kind="trial"),
    line(4, "considered", "curator:9004", task="T1", skill="lower_slowly", disposition="share_skill", why="two runs end as predicted", entry="lower_slowly", evidence=["r1"]),
    line(5, "considered", "curator:9004", task="T1", skill="open_wide", disposition="keep_local", why="one run, one scene", entry=None),
    line(6, "check_routed", "rule", check="c1", skill="lower_slowly", route="evaluator", status="to_run", asked_by="curator:9004"),
    line(7, "candidate", "curator:9004", decision="template", summary="share the slow lowering", entries=[{"skill": "lower_slowly", "change": "added"}], package="t-c1", checks=["c1"], scopes=[]),
    line(8, "check_run", "rule", check="c1", run="r2", version="candidate", case="d2", task="T1"),
    line(9, "verdict", "curator:9005", check="c1", decision="narrow", why="it held on a level plate only"),
    line(10, "candidate", "curator:9005", decision="narrow", summary="narrowed", entries=[{"skill": "lower_slowly", "change": "narrowed"}], package="t-c2", checks=[], scopes=[{"skill": "lower_slowly", "supported": True}]),
    line(11, "scope_checked", "host", skill="lower_slowly", supported=True, status="supported", session="9005"),
    line(12, "candidate_settled", "host", decision="publish", reasons=[], version="L1", candidate="t-c2"),
]


def test_the_role_that_first_proposed_a_shared_skill_is_the_first_hand_over_on_record_that_names_it():
    told = study.provenance_of("lower_slowly", SHARED)
    assert told["first_proposed_by"] == {"role": "actor", "session": "9002", "step": "actor_hand_over", "index": 1, "as": "a skill of the task's own, in the declaration it handed over"}
    assert told["proposed_for_sharing_by"] == {"role": "curator", "session": "9004", "step": "considered", "index": 4, "disposition": "share_skill", "why": "two runs end as predicted"}
    # every appearance is kept, in order, with who chose: the Proposer's question that names it is one
    assert [(item["role"], item["step"]) for item in told["appearances"]] == [
        ("actor", "actor_hand_over"), ("proposer", "proposal_accepted"), ("curator", "considered"), ("curator", "candidate"), ("curator", "candidate"),
    ]
    assert told["appearances"][1]["as"] == "the question of a trial names it" and told["appearances"][1]["question"].startswith("Does lower_slowly")


def test_knowledge_that_first_appears_in_a_curators_candidate_was_first_proposed_by_the_curator():
    log = [line(0, "candidate", "curator:9010", decision="template", summary="a check", entries=[{"skill": "check_level", "change": "added"}], package="t-c1", checks=[], scopes=[]),
           line(1, "candidate_settled", "host", decision="keep_as_candidate", reasons=["no run executed it"], version=None, candidate="t-c1")]
    told = study.provenance_of("check_level", log)
    assert told["first_proposed_by"]["role"] == "curator" and told["first_proposed_by"]["session"] == "9010" and told["proposed_for_sharing_by"]["step"] == "candidate"
    assert told["released"] == {"decision": "keep_as_candidate", "version": None, "reasons": ["no run executed it"], "index": 1}


def test_a_name_is_matched_as_a_whole_word_and_a_cycle_that_never_names_it_says_so():
    log = [line(0, "proposal_accepted", "proposer:9003", decision="trial", question="Does lower_slowly_twice hold?", for_check=None)]
    told = study.provenance_of("lower_slowly", log)
    assert told["appearances"] == [] and told["first_proposed_by"] is None and told["proposed_for_sharing_by"] is None
    assert told["verification"]["scope_effect"] == "not_checked_before_release" and told["released"] is None


def test_how_verification_affected_the_scope_is_read_from_the_checks_the_verdicts_and_the_changes_listed():
    told = study.provenance_of("lower_slowly", SHARED)["verification"]
    assert told["checks"] == [{"check": "c1", "route": "evaluator", "status": "to_run", "asked_by": "curator:9004", "runs": ["r2"], "verdict": {"decision": "narrow", "why": "it held on a level plate only", "by": "curator:9005"}}]
    assert told["changes_listed"] == ["added", "narrowed"] and told["claims_of_scope_checked"] == [{"supported": True, "status": "supported", "session": "9005"}]
    assert told["scope_effect"] == "narrowed_after_verification"
    assert study.provenance_of("lower_slowly", SHARED)["released"] == {"decision": "publish", "version": "L1", "reasons": [], "index": 12}


@pytest.mark.parametrize(
    "verdict, changes, effect",
    [
        ("retain", ["added", "added"], "unchanged_by_verification"),
        ("revise", ["added", "changed"], "revised_after_verification"),
        ("withdraw", ["added", "withdrawn"], "withdrawn_after_verification"),
        ("narrow", ["added", "split"], "narrowed_after_verification"),
    ],
)
def test_the_effect_of_verification_on_the_scope(verdict, changes, effect):
    log = [
        line(0, "check_routed", "rule", check="c1", skill="s", route="proposer", status="to_run", asked_by="curator:1"),
        line(1, "candidate", "curator:1", decision="template", summary="", entries=[{"skill": "s", "change": changes[0]}], package="p1", checks=["c1"], scopes=[]),
        line(2, "verdict", "curator:2", check="c1", decision=verdict, why="w"),
        line(3, "candidate", "curator:2", decision="template", summary="", entries=[{"skill": "s", "change": changes[1]}], package="p2", checks=[], scopes=[]),
    ]
    assert study.provenance_of("s", log)["verification"]["scope_effect"] == effect


def test_knowledge_released_without_a_check_of_its_own_says_so_and_a_skill_kept_local_is_told_as_kept_local():
    log = [line(0, "candidate", "curator:1", decision="template", summary="", entries=[{"skill": "s", "change": "added"}], package="p1", checks=[], scopes=[]),
           line(1, "candidate_settled", "host", decision="publish", reasons=[], version="L1", candidate="p1")]
    assert study.provenance_of("s", log)["verification"] == {"checks": [], "changes_listed": ["added"], "claims_of_scope_checked": [], "scope_effect": "not_checked_before_release"}
    kept = study.provenance_of("open_wide", SHARED)
    assert kept["proposed_for_sharing_by"] is None and kept["kept_local"] == [{"by": "curator:9004", "why": "one run, one scene", "index": 5}]
    assert kept["first_proposed_by"]["role"] == "actor"


# ----------------------------------------------------------------------------- whether a later task used it
TRACES = {
    "r10": {"task": "T2", "registered": ["lower_slowly"], "skills": {"lower_slowly": {"available": True, "registered": True, "selected": 2, "executed": 1, "done": 1, "verified": 1}}, "library_functions": {"descend": 40}},
    "r11": {"task": "T2", "registered": ["lower_slowly"], "skills": {"lower_slowly": {"available": True, "registered": True, "selected": 1, "executed": 1, "done": 1, "verified": 0}}, "library_functions": {}},
    "r12": {"task": "T2", "registered": [], "skills": {"lower_slowly": {"available": True, "registered": False, "selected": 0, "executed": 0, "done": 0, "verified": 0}}, "library_functions": {}},
}


def test_whether_a_later_task_used_a_shared_skill_is_counted_from_its_runs():
    told = study.later_use({"name": "lower_slowly", "kind": "skill_entry"}, task="T2", traces=TRACES)
    assert told == {"task": "T2", "runs": 3, "available_in_runs": 3, "registered_in_runs": 2, "selected": 3, "executed": 2, "verified": 1, "used": True, "ending": "verified"}
    unused = study.later_use({"name": "lower_slowly", "kind": "skill_entry"}, task="T2", traces={"r12": TRACES["r12"]})
    assert unused["used"] is False and unused["ending"] == "not_registered" and unused["available_in_runs"] == 1


def test_whether_a_later_task_used_a_learned_helper_is_whether_it_sent_control_steps():
    told = study.later_use({"name": "descend", "kind": "learned_helper"}, task="T2", traces=TRACES)
    assert told == {"task": "T2", "runs": 3, "runs_in_which_it_sent_control_steps": 1, "control_steps": 40, "used": True}
    assert study.later_use({"name": "ascend", "kind": "learned_helper"}, task="T2", traces=TRACES)["used"] is False


def test_documentation_has_no_use_a_record_can_show():
    told = study.later_use({"name": "README.md", "kind": "scope_or_documentation"}, task="T2", traces=TRACES)
    assert told == {"task": "T2", "runs": 3, "used": None, "why": "what a session read of a documentation is not on the record of a run"}


# ----------------------------------------------------------------------------- the file of a study
def test_the_provenance_of_a_boundary_is_written_once_and_later_use_is_added_to_it(tmp_path):
    path = tmp_path / study.PROVENANCE_FILE
    items = [{"name": "lower_slowly", "kind": "skill_entry", "change": "added"}, {"name": "open_wide", "kind": "skill_entry", "change": "considered_and_kept_local"}]
    told = study.record_provenance(path, after="T1", library_before="L0", library_after="L1", items=items, log=SHARED, time=5.0)
    assert [entry["name"] for entry in told["items"]] == ["lower_slowly", "open_wide"] and told["after"] == "T1" and told["library"] == {"before": "L0", "after": "L1"}
    assert told["items"][0]["first_proposed_by"]["role"] == "actor" and told["items"][0]["verification"]["scope_effect"] == "narrowed_after_verification"
    assert told["items"][0]["later_use"] == []
    with pytest.raises(ValueError, match="recorded already"):
        study.record_provenance(path, after="T1", library_before="L0", library_after="L1", items=items, log=SHARED, time=6.0)
    added = study.add_later_use(path, task="T2", traces=TRACES, library_at_the_start="L1", time=7.0)
    assert added == {"task": "T2", "items": 2, "used": ["lower_slowly"]}
    kept = json.loads(path.read_text())
    assert kept["boundaries"][0]["items"][0]["later_use"] == [{"task": "T2", "runs": 3, "available_in_runs": 3, "registered_in_runs": 2, "selected": 3, "executed": 2, "verified": 1, "used": True, "ending": "verified", "library_at_the_start": "L1", "time": 7.0}]
    with pytest.raises(ValueError, match="told already"):
        study.add_later_use(path, task="T2", traces=TRACES, library_at_the_start="L1", time=8.0)
    # a second boundary is added after the first, and the use by a task is told of every item on record before it
    study.record_provenance(path, after="T2", library_before="L1", library_after="L1", items=[], log=[], time=9.0)
    assert [entry["after"] for entry in json.loads(path.read_text())["boundaries"]] == ["T1", "T2"]


def test_a_boundary_at_which_nothing_was_proposed_is_recorded_as_such(tmp_path):
    told = study.record_provenance(tmp_path / study.PROVENANCE_FILE, after="T1", library_before="L0", library_after="L0", items=[], log=[line(0, "cycle_opened", "host")], time=1.0)
    assert told["items"] == [] and told["nothing_proposed_for_the_library"] is True


# ----------------------------------------------------------------------------- what a boundary is about
def test_the_items_of_a_boundary_are_what_differs_in_the_library_and_what_the_cycle_considered():
    differences = {
        "catalog": {"added": ["lower_slowly"], "withdrawn": ["old_skill"], "changed": []},
        "functions": {"added": ["descend"], "changed": ["approach"], "removed": []},
        "what_differs": ["a skill was added to the catalog: lower_slowly", "a skill of the catalog was withdrawn: old_skill", "functions of the library's sources were added: descend",
                         "functions of the library's sources were changed: approach", "the library's documentation differs"],
    }
    items = study.shared_items(differences, SHARED)
    assert items == [
        {"name": "lower_slowly", "kind": "skill_entry", "change": "added"},
        {"name": "old_skill", "kind": "skill_entry", "change": "withdrawn"},
        {"name": "descend", "kind": "learned_helper", "change": "added"},
        {"name": "approach", "kind": "learned_helper", "change": "changed"},
        {"name": "the library's documentation differs", "kind": "scope_or_documentation", "change": "differs"},
        {"name": "open_wide", "kind": "skill_entry", "change": "considered_and_kept_local"},
    ]


def test_a_library_that_was_retained_still_tells_what_was_considered_or_proposed_and_not_released():
    log = [
        line(0, "considered", "curator:1", task="T1", skill="open_wide", disposition="keep_local", why="w", entry=None),
        line(1, "candidate", "curator:1", decision="template", summary="", entries=[{"skill": "check_level", "change": "added"}], package="p1", checks=[], scopes=[{"skill": "turn_lid", "supported": True}]),
        line(2, "candidate_settled", "host", decision="reject", reasons=["a run was lost"], version=None, candidate="p1"),
    ]
    assert study.shared_items(None, log) == [
        {"name": "open_wide", "kind": "skill_entry", "change": "considered_and_kept_local"},
        {"name": "check_level", "kind": "skill_entry", "change": "proposed_and_not_released"},
        {"name": "turn_lid", "kind": "skill_entry", "change": "proposed_and_not_released"},
    ]
    assert study.shared_items(None, []) == []
