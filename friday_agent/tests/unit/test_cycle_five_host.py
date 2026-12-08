"""The host's rules of the fifth version of the cycle's harness that decide who is given a failing run (framework 0.43.2), on a stand-in host.

The steps of a cycle are walked through the driver by the host-side acceptance. These tests hold the two rules whose
order matters and that no other unit test reads: where a counterexample to a program as it was frozen goes, and which
runs a revision made while the Proposer's questions are put is run from.
"""
from __future__ import annotations

from typing import Any

from friday_agent import cycle_five
from friday_agent.cycle_five_host import FiveCore


class Host(FiveCore):
    """A stand-in for the host of one cycle: the registration's terms, a record that keeps its lines, and nothing that runs."""

    task, tag = "t1", "p"

    def __init__(self, package: Any = None, **terms: Any) -> None:
        self.logged: list[dict[str, Any]] = []
        self.package, self.terms = package, terms

    def reg(self) -> dict[str, Any]:
        return {"cycle_harness": 5, "pilot": {"late": {"revisions": 1}, "ordinary": {"start": "d53", **self.terms}}, "cases": {"t1": {"d51": {"cases": "dev"}, "d53": {"cases": "dev"}}}}

    def log(self) -> "Host":
        return self

    def add(self, step: str, **told: Any) -> dict[str, Any]:
        self.logged.append({"step": step, **told})
        return told

    @staticmethod
    def pilot_book(state: dict[str, Any]) -> dict[str, Any]:
        return state.setdefault("pilot", {"first": {"frozen": {"part": "0078"}}, "challenge": {"revisions": 1}, "questions": []})

    def pilot_terms(self) -> dict[str, Any]:
        return {"challenge_revisions": 2}

    def published_label(self, state: Any) -> str:
        return "p-L0"

    def handover(self, session: str) -> dict[str, Any]:
        return {"parent_session": "0050"}

    def bundle_of(self, run: str) -> str:
        return "ab" * 32

    def package_dir(self, label: str) -> Any:
        return self.package


def _state(task: str = "t1", *, original_ok: bool = False, copy_ok: bool = True, eligible: bool = True) -> dict[str, Any]:
    side = lambda name, version, ok, **more: {"name": name, "task": task, "case": "d51", "version": version, "completed": ok, "contradicted": False, "quality": {"1": "met" if ok else "violated", "2": "met"}, **more}  # noqa: E731
    run = {"session": "0078" if task == "t1" else "0050x1a2b", "package": "p-L0", "cases": "dev", "case": "d51", "task": task, "valid": True, "kind": "check"}
    return {"part": "0078", "published": "L0", "unseen": [], "runs": {"c-p": run, "c-c": {**run, "session": "0083", "package": "p-c1"}},
            "curation": {"results": {"hold-1": {"status": "run", "route": "evaluator", "skill": "steady", "asked_in": "0104", "eligible": {f"{task}|d51": {"run": "p-d51-0078", "source": "the Actor's development"}} if eligible else {},
                                                "runs": [side("c-p", "published", original_ok), side("c-c", "candidate", copy_ok, function={"tool_calls": 1})]}}}}


def test_a_program_of_the_task_that_fails_from_a_start_it_had_completed_goes_to_its_actor_and_both_runs_are_named():
    host, state = Host(), _state()
    host.judge_late(state)
    late = state["pilot"]["late"]
    assert late["pending"] == ["c-p"] and state["unseen"] == ["c-p"]      # the Actor's route, as for any counterexample to the program of the task this cycle learns
    assert late["found"][0]["completed_before"] == "p-d51-0078" and late["found"][0]["why"] is None and "repair" not in late["found"][0]
    told = next(entry for entry in host.logged if entry["step"] == "late_counterexample")
    assert told["goes_to_the_actor"] is True and told["the_program_had_completed_this_start_before"] == "p-d51-0078" and told["both_runs_stay_on_record"] is True
    row = state["pilot"]["attribution"][0]
    assert (row["attribution"], row["entry_ran_in_the_copy"], row["success_kept"], row["eligible_by"]) == ("original_program", True, None, "p-d51-0078")      # nothing is said of success kept where the program itself did not keep it
    read = next(entry for entry in host.logged if entry["step"] == "replacement_read")
    assert read["activity"] == cycle_five.ACTIVITIES[0] and read["selected_by"] == "curator:0104" and read["starts"][0]["original"] == "c-p"
    host.judge_late(state)      # a start of a check is read once
    assert len(late["found"]) == 1 and len(state["pilot"]["attribution"]) == 1
    # A start that was no eligible case when it was asked for (a run the Proposer designed) takes the same route, and nothing is said of an earlier run.
    other, plain = Host(), _state(eligible=False)
    other.judge_late(plain)
    assert plain["pilot"]["late"]["pending"] == ["c-p"] and "completed_before" not in plain["pilot"]["late"]["found"][0]
    assert "the_program_had_completed_this_start_before" not in next(entry for entry in other.logged if entry["step"] == "late_counterexample")


def test_no_actor_is_called_when_no_revision_is_left_or_the_program_is_an_earlier_tasks(tmp_path):
    host, state = Host(), _state()
    host.five_book(state)["late"]["revisions"] = 1
    host.judge_late(state)
    late = state["pilot"]["late"]
    assert late["pending"] == [] and state["unseen"] == [] and late["found"][0]["why"].startswith("No revision of the program after a late counterexample is left") and late["found"][0]["completed_before"] == "p-d51-0078"
    (tmp_path / "README.md").write_text("a package\n")
    earlier, told = Host(package=tmp_path), _state("t0")
    earlier.judge_late(told)
    found = told["pilot"]["late"]["found"][0]
    assert told["pilot"]["late"]["pending"] == [] and told["unseen"] == [] and found["repair"] == cycle_five.REPAIR_PENDING and found["part"] == "0050" and found["completed_before"] == "p-d51-0078"
    assert [entry["step"] for entry in earlier.logged if entry["step"] in ("repair_pending", "late_counterexample")] == ["repair_pending", "late_counterexample"]
    assert next(entry for entry in earlier.logged if entry["step"] == "late_counterexample")["goes_to_the_actor"] is False
    # A failure of the copy alone is the candidate's: nothing is found against a program, and the two readings say what the record shows.
    alone, kept = Host(), _state(original_ok=True, copy_ok=False)
    alone.judge_late(kept)
    row = kept["pilot"]["attribution"][0]
    assert kept["pilot"]["late"]["found"] == [] and (row["attribution"], row["entry_ran_in_the_copy"], row["success_kept"]) == ("candidate_only", True, False)


def test_a_revision_made_while_the_proposers_questions_are_put_is_run_from_the_ordinary_start_at_most_twice():
    host = Host()
    state = {"part": "0079", "published": "L0", "runs": {}}
    host.five_book(state)["ordinary"] = {"start": "d53", "program": "0078", "run": "p-d53-0078", "judged": True, "signs": []}
    tests = [("d01", "p-0101", "d01"), ("d51", "dev", "d51")]
    first = host.ordinary_retest(state, "0079", {"five": None}, tests, parent="0078")
    assert first == [*tests, ("d53", "dev", "d53")] and state["pilot"]["ordinary"]["reruns"] == [{"program": "0079", "parent": "0078", "planned": "p-d53-0079", "added_by_this_rule": True, "read": False}]
    planned = host.logged[-1]
    assert (planned["step"], planned["n"], planned["at_most"], planned["activity"], planned["selected_by"]) == ("ordinary_rerun_planned", 1, 2, cycle_five.ACTIVITIES[2], "the host, by the registered rule")
    # A revision that is handed the failing run from the ordinary start is run from it by the rule of every revision: the further run is counted, and no start is named twice.
    second = host.ordinary_retest(state, "0080", {"five": None}, [*tests, ("d53", "dev", "d53")], parent="0079")
    assert second == [*tests, ("d53", "dev", "d53")] and state["pilot"]["ordinary"]["reruns"][1]["added_by_this_rule"] is False and host.logged[-1]["n"] == 2
    # The registered number of further runs is used: a third revision is not run from it, whatever names it.
    third = host.ordinary_retest(state, "0081", {"five": None}, [*tests, ("d53", "dev", "d53")], parent="0080")
    assert third == tests and len(state["pilot"]["ordinary"]["reruns"]) == 2 and host.logged[-1]["step"] == "ordinary_rerun_not_made"
    # A revision after a counterexample found late is run from every start the version before it ran from by its own rule: its run from the ordinary start is the host's check of that version and counts as none of the two.
    late = host.ordinary_retest(state, "0082", {"five": "late"}, [("d53", "dev", "d53"), ("d51", "dev", "d51")], parent="0081")
    assert late == [("d53", "dev", "d53"), ("d51", "dev", "d51")] and state["pilot"]["ordinary"]["reruns"][-1] == {"program": "0082", "parent": "0081", "planned": "p-d53-0082", "added_by_this_rule": False, "late": True, "read": False}
    assert host.logged[-1]["counts_as_a_further_run"] is False and host.ordinary_retest(state, "0083", {"five": "late"}, [("d51", "dev", "d51")], parent="0082") == [("d51", "dev", "d51")]
    # Before a first program is frozen no ordinary start is on record, and a revision is run from what its own rule names.
    fresh = {"part": "0001", "published": "L0", "runs": {}}
    assert Host().ordinary_retest(fresh, "0002", {"five": None}, tests, parent="0001") == tests
    assert Host(reruns=0).five_terms()["ordinary_reruns"] == 0 and Host().five_terms()["ordinary_reruns"] == 2 and Host().five_terms()["reselections"] == 1
