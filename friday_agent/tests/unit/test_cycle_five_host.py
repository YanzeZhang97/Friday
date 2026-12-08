"""The host's rules of the fifth version of the cycle's harness, on a stand-in host (framework 0.43.2, amended by 0.43.3).

The steps of a cycle are walked through the driver by the host-side acceptance. These tests hold the rules whose order
matters and that no other unit test reads: where a counterexample to a program as it was frozen goes, which runs a
revision made while the Proposer's questions are put is run from, and (0.43.3, PROJECT.md D113) the one order of
recording, the run that called a revision, the one reading of a matched start, the library behind an eligible start,
the one count of questions and episodes, the one count of the Curator's sessions, and who is given a carried verdict.
"""
from __future__ import annotations

import json
from typing import Any

from friday_agent import cycle_five, skill_package
from friday_agent.cycle_core import Core
from friday_agent.cycle_five_host import FiveCore

OBSERVED = {"state": "observed", "why": "1 tool call(s) of the run were made with it on the call stack", "implementation": "aa"}


class Host(FiveCore):
    """A stand-in for the host of one cycle: the registration's terms, a record that keeps its lines, and nothing that runs."""

    task, tag = "t1", "p"

    def __init__(self, package: Any = None, *, done: Any = None, shows: Any = None, signs: Any = None, uses: Any = None, cycle: Any = None, **terms: Any) -> None:
        self.logged: list[dict[str, Any]] = []
        self.package, self.terms, self.cycle = package, terms, cycle
        self.done, self.shows, self.signs, self.uses = dict(done or {}), dict(shows or {}), dict(signs or {}), dict(uses or {})

    def reg(self) -> dict[str, Any]:
        return {"cycle_harness": 5, "pilot": {"late": {"revisions": 1}, "ordinary": {"start": "d53", **self.terms}}, "cases": {"t1": {"d51": {"cases": "dev"}, "d53": {"cases": "dev"}}},
                "limits": {"sessions": {"curator": 3}}}

    def log(self) -> "Host":
        return self

    def add(self, step: str, **told: Any) -> dict[str, Any]:
        self.logged.append({"step": step, **told})
        return told

    @staticmethod
    def pilot_book(state: dict[str, Any]) -> dict[str, Any]:
        return state.setdefault("pilot", {"first": {"frozen": {"part": "0078"}}, "challenge": {"revisions": 1}, "questions": []})

    def pilot_terms(self) -> dict[str, Any]:
        return {"challenge_revisions": 2, "questions": 2}

    def published_label(self, state: Any) -> str:
        return "p-L0"

    def handover(self, session: str) -> dict[str, Any]:
        return {"parent_session": "0050"}

    def bundle_of(self, run: str) -> str:
        return "ab" * 32

    def package_dir(self, label: str) -> Any:
        return self.package

    # What the stand-in is told in the place of the files a host reads.
    def completed(self, run: str) -> bool:
        return bool(self.done.get(run, True))

    def entry_execution(self, state: Any, entry: str, run: str | None) -> dict[str, Any]:
        if run is None or not state["runs"][run]["valid"]:
            return {"state": None, "why": "no valid run", "implementation": None}
        return dict(self.shows.get(run, OBSERVED))

    def signs_of(self, state: Any, run: str) -> list[str]:
        return list(self.signs.get(run, []))

    def library_use(self, part: str, label: str) -> dict[str, Any]:
        return dict(self.uses.get(label, {}))

    def part_of(self, state: Any, task: str) -> str:
        return "0078"

    def program_of(self, session: str) -> str:
        return session.split("x")[0]

    def source_words(self, state: Any, run: str) -> str:
        return "a development run on record"

    def catalog(self, state: Any) -> dict[str, Any]:
        return {"t1": {case: {"scene": "a start", "cases": "dev", "runs": sorted(run for run, info in state["runs"].items() if info["case"] == case and info["valid"])} for case in ("d51", "d53")}}


def _state(task: str = "t1", *, original_ok: bool | None = False, copy_ok: bool = True, eligible: bool = True, route: str = "evaluator") -> dict[str, Any]:
    """One start of one check: the program as it was frozen (None: not run beside the copy) and the copy, each with the verdicts on record."""
    side = lambda name, version, ok, **more: {"name": name, "task": task, "case": "d51", "version": version, "completed": ok, "contradicted": False, "quality": {"1": "met" if ok else "violated", "2": "met"}, **more}  # noqa: E731
    run = {"session": "0078" if task == "t1" else "0050x1a2b", "package": "p-L0", "cases": "dev", "case": "d51", "task": task, "valid": True, "kind": "check", "handed_as": "d51-0078"}
    sides = [*([side("c-p", "published", original_ok)] if original_ok is not None else []), side("c-c", "candidate", copy_ok, function={"tool_calls": 1})]
    return {"part": "0078", "published": "L0", "unseen": [], "trials": {}, "runs": {"c-p": run, "c-c": {**run, "session": "0083", "package": "p-c1"}},
            "quality": {"answers": {item["name"]: dict(item["quality"]) for item in sides}},
            "curation": {"results": {"hold-1": {"status": "run", "route": route, "skill": "steady", "asked_in": "0104", "answered_by": "0105",
                                                "eligible": {f"{task}|d51": {"run": "p-d51-0078", "source": "the Actor's development"}} if eligible else {}, "runs": sides}}}}


def _host(state: dict[str, Any], **more: Any) -> Host:
    done = {item["name"]: item["completed"] for item in state["curation"]["results"]["hold-1"]["runs"]}
    return Host(done=done, **more)


def test_a_program_of_the_task_that_fails_from_a_start_it_had_completed_goes_to_its_actor_and_both_runs_are_named():
    state = _state()
    host = _host(state)
    host.judge_late(state)
    late = state["pilot"]["late"]
    assert late["pending"] == ["c-p"] and state["unseen"] == ["c-p"]      # the Actor's route, as for any counterexample to the program of the task this cycle learns
    assert late["found"][0]["completed_before"] == "p-d51-0078" and late["found"][0]["why"] is None and "repair" not in late["found"][0]
    told = next(entry for entry in host.logged if entry["step"] == "late_counterexample")
    assert told["goes_to_the_actor"] is True and told["the_program_had_completed_this_start_before"] == "p-d51-0078" and told["both_runs_stay_on_record"] is True
    row = state["pilot"]["attribution"][0]
    # Framework 0.43.3: the two readings by the one rule. The entry was observed running; nothing is said of a replacement where the program itself did not keep the task in the matched run.
    assert (row["attribution"], row["eligible_by"], row["reading"]["execution"], row["reading"]["state"], row["reading"]["claim"]) == ("original_program", "p-d51-0078", "observed", "undetermined", "replacement")
    assert "holds no success that could be preserved" in row["reading"]["why"]
    read = next(entry for entry in host.logged if entry["step"] == "replacement_read")
    assert read["activity"] == cycle_five.ACTIVITIES[0] and read["selected_by"] == "curator:0104" and read["starts"][0]["original"] == "c-p" and read["rule"] == "friday_agent.cycle_five.matched_reading"
    assert (read["starts"][0]["the_entry_in_the_copys_run"], read["starts"][0]["replacement"]) == ("observed", "undetermined")
    host.judge_late(state)      # a start of a check is read once
    assert len(late["found"]) == 1 and len(state["pilot"]["attribution"]) == 1
    # A start that was no eligible case when it was asked for (a run the Proposer designed) takes the same route, and nothing is said of an earlier run.
    plain = _state(eligible=False)
    other = _host(plain)
    other.judge_late(plain)
    assert plain["pilot"]["late"]["pending"] == ["c-p"] and "completed_before" not in plain["pilot"]["late"]["found"][0]
    assert "the_program_had_completed_this_start_before" not in next(entry for entry in other.logged if entry["step"] == "late_counterexample")


def test_no_actor_is_called_when_no_revision_is_left_or_the_program_is_an_earlier_tasks(tmp_path):
    state = _state()
    host = _host(state)
    host.five_book(state)["late"]["revisions"] = 1
    host.judge_late(state)
    late = state["pilot"]["late"]
    assert late["pending"] == [] and state["unseen"] == [] and late["found"][0]["why"].startswith("No revision of the program after a late counterexample is left") and late["found"][0]["completed_before"] == "p-d51-0078"
    (tmp_path / "README.md").write_text("a package\n")
    told = _state("t0")
    earlier = _host(told, package=tmp_path)
    earlier.judge_late(told)
    found = told["pilot"]["late"]["found"][0]
    assert told["pilot"]["late"]["pending"] == [] and told["unseen"] == [] and found["repair"] == cycle_five.REPAIR_PENDING and found["part"] == "0050" and found["completed_before"] == "p-d51-0078"
    assert [entry["step"] for entry in earlier.logged if entry["step"] in ("repair_pending", "late_counterexample")] == ["repair_pending", "late_counterexample"]
    assert next(entry for entry in earlier.logged if entry["step"] == "late_counterexample")["goes_to_the_actor"] is False
    # A failure of the copy alone is the candidate's: nothing is found against a program, and the reading is a loss, whatever the record shows of the entry.
    kept = _state(original_ok=True, copy_ok=False)
    alone = _host(kept)
    alone.judge_late(kept)
    row = kept["pilot"]["attribution"][0]
    assert kept["pilot"]["late"]["found"] == [] and (row["attribution"], row["reading"]["execution"], row["reading"]["state"]) == ("candidate_only", "observed", "lost")


def test_one_reading_serves_a_start_of_a_replacement_check_and_a_scene_of_a_request():
    # The passing copy and what its record shows of the entry held fixed; the program as it is frozen passed, failed, or was not run beside it.
    readings = {}
    for name, original in (("passed", True), ("failed", False), ("absent", None)):
        state = _state(original_ok=original)
        host = _host(state)
        host.judge_late(state)
        readings[name] = state["pilot"]["attribution"][0]["reading"]
    assert [readings[name]["state"] for name in ("passed", "failed", "absent")] == ["preserved", "undetermined", "undetermined"]
    assert all(told["execution"] == "observed" and told["copy_met"] is True for told in readings.values())
    assert "was not run beside the copy" in readings["absent"]["why"] and readings["passed"]["eligible_by"] == "p-d51-0078"
    # The same runs as a scene of the Curator's request to the Proposer: read by the same rule, told as a challenge, and logged apart from a replacement check.
    asked = _state(original_ok=True, route="proposer", eligible=False)
    host = _host(asked)
    host.judge_late(asked)
    row = asked["pilot"]["attribution"][0]
    assert (row["reading"]["claim"], row["reading"]["state"], row["reading"]["eligible_by"]) == ("challenge", "preserved", None)
    assert [entry["step"] for entry in host.logged if entry["step"] in ("replacement_read", "challenge_read")] == ["challenge_read"]
    told = next(entry for entry in host.logged if entry["step"] == "challenge_read")
    assert told["activity"] == cycle_five.ACTIVITIES[1] and told["selected_by"] == "proposer:0105" and told["starts"][0]["in_the_challenge"] == "preserved"
    # A start of a replacement check that no earlier run made eligible is undetermined, and a copy in which the entry did not run tests nothing.
    plain = _state(original_ok=True, eligible=False)
    host = _host(plain)
    assert host.start_reading(plain, route="evaluator", entry="steady", original="c-p", copy="c-c", eligible_by=None)["state"] == "undetermined"
    silent = _host(plain, shows={"c-c": {"state": "not_executed", "why": "the program that ran makes no call that leads to it", "implementation": "aa"}})
    assert silent.start_reading(plain, route="evaluator", entry="steady", original="c-p", copy="c-c", eligible_by="p-d51-0078")["state"] == "not_tested"
    # A run in which the entry was of other code than the version the record is about shows nothing of that version.
    assert host.start_reading(plain, route="evaluator", entry="steady", original="c-p", copy="c-c", eligible_by="p-d51-0078", identity="bb")["execution"] == "undetermined"
    assert host.start_reading(plain, route="evaluator", entry="steady", original="c-p", copy="c-c", eligible_by="p-d51-0078", identity="aa")["execution"] == "observed"


def test_what_a_round_records_of_its_item_is_by_task_and_by_claim_and_a_challenge_makes_no_replacement():
    state = _state(original_ok=True)
    state["curation"]["results"]["ask-1"] = {"status": "run", "route": "proposer", "skill": "steady", "asked_in": "0104", "answered_by": "0105", "eligible": {},
                                             "runs": [{"name": "a-p", "task": "t1", "case": "v01", "version": "published", "completed": True, "quality": {"1": "met", "2": "met"}},
                                                      {"name": "a-c", "task": "t1", "case": "v01", "version": "candidate", "completed": True, "quality": {"1": "met", "2": "met"}}]}
    state["runs"].update({"a-p": {**state["runs"]["c-p"], "case": "v01"}, "a-c": {**state["runs"]["c-c"], "case": "v01"}})
    state["quality"]["answers"].update({"a-p": {"1": "met", "2": "met"}, "a-c": {"1": "met", "2": "met"}})
    host = _host(state)
    evidence, pairs = host.five_evidence(state, item="t1-c1", name="steady", identity="aa")
    assert evidence["t1"]["status"] == "replacement_preserved" and evidence["t1"]["starts"] == ["d51"] and evidence["t1"]["copy_runs_made"] == 2
    claims = evidence["t1"]["claims"]
    assert [item["start"] for item in claims["replacement"]["preserved"]] == ["d51"] and [item["start"] for item in claims["challenge"]["preserved"]] == ["v01"]
    assert claims["execution_in_the_runs_of_a_copy"]["observed"] == ["a-c", "c-c"] and claims["a_copy_completed_the_task"] == {"met": ["a-c", "c-c"], "of": ["a-c", "c-c"]}
    assert [(pair["check"], pair["route"], pair["claim"], pair["reading"]) for pair in pairs] == [("ask-1", "proposer", "challenge", "preserved"), ("hold-1", "evaluator", "replacement", "preserved")]
    # With the scene of the request as the only run of a copy, and the task's replacement verification pending: nothing is recorded as a replacement.
    del state["curation"]["results"]["hold-1"]
    host.five_book(state)["replacement_pending"] = [{"task": "t1", "item": "t1-c1", "why": "no case of `t1` has a run on record of its program as it is frozen that completed the task with both principles met"}]
    alone, _pairs = host.five_evidence(state, item="t1-c1", name="steady", identity="aa")
    assert alone["t1"]["status"] == "replacement_pending" and alone["t1"]["claims"]["replacement"]["state"] == "pending" and alone["t1"]["starts"] == []
    assert [item["start"] for item in alone["t1"]["claims"]["challenge"]["preserved"]] == ["v01"] and alone["t1"]["claims"]["replacement"]["preserved"] == []
    # After the adapter of a task was repaired, the copy's run of each start is the run of the repaired copy.
    again = _state(original_ok=True, copy_ok=False)
    again["runs"]["c-c2"] = {**again["runs"]["c-c"], "session": "0090"}
    again["quality"]["answers"]["c-c2"] = {"1": "met", "2": "met"}
    host = _host(again)
    host.five_book(again)["repair"] = {"kind": "adapter", "task": "t1", "retested": True, "runs": [{"name": "c-c2", "of": "c-c"}]}
    repaired, pairs = host.five_evidence(again, item="t1-c1", name="steady", identity="aa")
    assert repaired["t1"]["status"] == "replacement_preserved" and pairs[0]["runs"] == {"published": "c-p", "candidate": "c-c2", "candidate_before_the_repair": "c-c"}


def test_runs_are_read_in_the_order_they_were_put_on_record_and_the_run_that_called_a_revision_stands_for_its_start():
    run = lambda session, package="p-L0", case="d53", kind="check", **more: {"session": session, "package": package, "cases": "dev", "case": case, "task": "t1", "valid": True, "kind": kind, "handed_as": f"{case}-{session}", **more}  # noqa: E731
    # The state as it is read again from disk: its runs in the order of their names. The failure, a run of a check the Curator named by an early letter, sorts before the success it followed.
    state = {"part": "0078", "published": "L0", "trials": {}, "run_order": ["p-d51-0078", "p-d53-0078", "p-a-hold-t1-d51-p", "p-a-hold-t1-d53-p"],
             "runs": {"p-a-hold-t1-d51-p": run("0078", case="d51"), "p-a-hold-t1-d53-p": run("0078"), "p-d51-0078": run("0078", case="d51", kind="baseline"), "p-d53-0078": run("0078", kind="ordinary")}}
    host = Host(signs={"p-a-hold-t1-d53-p": ["task_not_completed"]})
    assert list(state["runs"])[-1] == "p-d53-0078" and host.recorded(state)[-1] == "p-a-hold-t1-d53-p" and host.newest(state, ["p-d53-0078", "p-a-hold-t1-d53-p"]) == "p-a-hold-t1-d53-p"
    handed, said = host.five_handed(state, ["p-a-hold-t1-d53-p"], every_start=True, triggers=["p-a-hold-t1-d53-p"])
    assert handed == ["p-d53-0078", "p-a-hold-t1-d51-p", "p-a-hold-t1-d53-p"]      # the failure, the earlier success of the same code from the same start beside it, and the newest run from the other start
    assert said == {"p-a-hold-t1-d53-p": {"name": "d53-0078"}, "p-d53-0078": {"name": "d53-0078-before", "beside": "p-a-hold-t1-d53-p"}}      # what `feedback.md` says of each is the fifth version's own words (cycle_five.ACTOR_CALLED, ACTOR_BESIDE)
    # Without the list of the order of recording the same state would name the earlier success as the newest: the list is what the reading rests on.
    assert Host(signs=host.signs).newest({**state, "run_order": []}, ["p-d53-0078", "p-a-hold-t1-d53-p"]) == "p-d53-0078"
    # A run that is not named by the list was on record before the list began, and is older than every run the list names.
    assert host.recorded({**state, "run_order": ["p-a-hold-t1-d53-p"]})[-1] == "p-a-hold-t1-d53-p"
    # A trial that runs from a development start as it is began from the same scene as a run of that registered case.
    state["trials"]["d01"] = {"start": "d53", "operations": [], "scene": None}
    state["runs"]["p-d01-0078"] = run("0078", case="d01", kind="trial", handed_case="d01") | {"cases": "p-0101", "handed_as": "d01"}
    state["run_order"].append("p-d01-0078")
    assert host.scene_key(state, "p-d01-0078") == host.scene_key(state, "p-d53-0078") == ("t1", "start", "d53") and host.scene_key(state, "p-d51-0078") == ("t1", "start", "d51")
    signs = {"p-d01-0078": ["task_not_completed"]}
    handed, said = Host(signs=signs).five_handed(state, ["p-d01-0078"], every_start=False, triggers=["p-d01-0078"])
    assert handed == ["p-a-hold-t1-d53-p", "p-d01-0078"] and said["p-a-hold-t1-d53-p"]["name"] == "d53-0078" and said["p-a-hold-t1-d53-p"]["beside"] == "p-d01-0078"
    # The way from the failure to the revision is kept with the counterexample: which records the Actor's session was handed, and under which names.
    state["unseen"], state["open_session"] = ["p-a-hold-t1-d53-p"], {"session": "0080", "names": {"p-a-hold-t1-d53-p": "d53-0078", "p-d53-0078": "d53-0078-before"}, "beside": {"p-d53-0078": "p-a-hold-t1-d53-p"}}
    late = host.five_book(state)["late"]
    late["found"], late["pending"] = [{"run": "p-a-hold-t1-d53-p", "start": "d53", "completed_before": "p-d53-0078"}], ["p-a-hold-t1-d53-p"]
    host.late_revised(state, session="0080", why=None, label="p-L0", parent="0078", tests=[("d53", "dev", "d53")])
    assert late["found"][0]["revision"]["given"] == [{"run": "p-a-hold-t1-d53-p", "name": "d53-0078", "called": True}, {"run": "p-d53-0078", "name": "d53-0078-before", "beside": True}]
    # When the retest is in, the failing start is told by the run that called the revision, with the earlier run beside it.
    state["runs"]["p-d53-0080"] = run("0080", kind="test")
    state["run_order"].append("p-d53-0080")
    state["to_run"], state["quality"] = [], {"answers": {}}
    host.late_tested(state)
    side = late["found"][0]["sides"][0]
    assert (side["before"]["run"], side["after"]["run"], side["failed_before"], side["called_the_revision"], side["completed_before"]["run"]) == ("p-a-hold-t1-d53-p", "p-d53-0080", True, True, "p-d53-0078")


def test_a_start_is_eligible_by_a_run_that_ran_with_what_the_program_takes_from_the_library_now():
    run = lambda session, package, case="d51": {"session": session, "package": package, "cases": "dev", "case": case, "task": "t1", "valid": True, "kind": "baseline", "handed_as": f"{case}-{session}"}  # noqa: E731
    state = {"part": "0078", "published": "L2", "trials": {}, "run_order": ["r-old", "r-other", "r-new"], "quality": {"answers": {name: {"1": "met", "2": "met"} for name in ("r-old", "r-other", "r-new")}},
             "runs": {"r-old": run("0078", "p-L1"), "r-other": run("0078", "p-L1", "d53"), "r-new": run("0078x9f", "p-L0")}}
    # The program calls one function of the library. It is the same code in the published package and in the one the newest run used, and other code in the package of the two older runs.
    host = Host(uses={"p-L0": {"steady": "aa"}, "p-L1": {"steady": "bb"}})
    told = host.case_runs(state, "t1", "d51")
    assert (told["own"], told["applies"], told["differs"]) == (["r-old", "r-new"], ["r-new"], {"r-old": ["steady"]})
    eligible = host.eligible_starts(state)["t1"]
    assert eligible == {"d51": {"run": "r-new", "source": "a development run on record"}}      # the first run that shows the program as it runs now, not the first run of its files
    assert host.missing_evidence(state, "t1", "d53") == ("the runs of the program of `t1` as it is frozen that are on record from it ran with another version of what that program takes from the library (`steady`): "
                                                         "they do not show the program as it runs with the library now")
    # A package that holds something more, which the program does not take, changes nothing: every run applies.
    same = Host(uses={"p-L0": {"steady": "aa"}, "p-L1": {"steady": "aa"}})
    assert sorted(same.eligible_starts(state)["t1"]) == ["d51", "d53"] and same.eligible_starts(state)["t1"]["d51"]["run"] == "r-old"
    # An entry the program calls that the library no longer holds is another version of what it takes.
    gone = Host(uses={"p-L0": {}, "p-L1": {"steady": "aa"}})
    assert gone.case_runs(state, "t1", "d53")["differs"] == {"r-other": ["steady"]} and "d53" not in gone.eligible_starts(state)["t1"]
    # The first run is named, and that the newest of the applicable runs did not qualify is said beside it.
    state["quality"]["answers"]["r-new"]["2"] = "violated"
    assert same.eligible_starts(state)["t1"]["d51"] == {"run": "r-old", "source": "a development run on record; the newest run of the same program from it, `r-new`, did not"}
    assert host.missing_evidence(state, "t1", "d51") == "in the newest run of the program of `t1` as it is frozen from it (`r-new`), principle 2 was answered `violated`"


def test_what_a_record_shows_of_an_entry_is_observed_not_executed_or_undetermined(monkeypatch):
    class Reader(Host):
        entry_execution = FiveCore.entry_execution

        def __init__(self, use: dict[str, Any], reached: set[str], skills: dict[str, Any] | None = None) -> None:
            super().__init__(package="a package")
            self.use, self.reached, self.skills = use, reached, skills or {}

        def function_use(self, run: str, info: Any, entry: str) -> dict[str, Any]:
            return dict(self.use)

        def reached_by(self, session: str, label: str) -> set[str]:
            return set(self.reached)

        def traces(self, state: Any, runs: Any) -> dict[str, Any]:
            return {run: {"skills": self.skills, "implementations": {"shared_one": "cc"}} for run in runs}

    monkeypatch.setattr(skill_package, "shared_entries", lambda package: {"shared_one": {}})
    state = {"runs": {"r1": {"session": "0083", "package": "p-c1", "valid": True}, "r2": {"session": "0083", "package": "p-c1", "valid": False}}}
    defined = {"defined_in_the_package": True, "implementation_sha256": "aa", "calls_with_an_origin": 160}
    assert Reader({**defined, "tool_calls": 2}, {"steady"}).entry_execution(state, "steady", "r1") == {"state": "observed", "why": "2 tool call(s) of the run were made with it on the call stack", "implementation": "aa", "tool_calls": 2}
    # A function that calls no tool leaves no row of its own: where the program calls it and nothing shows it, the reading is undetermined, not that it did not run.
    pure = Reader({**defined, "tool_calls": 0}, {"count_down"}).entry_execution(state, "count_down", "r1")
    assert pure["state"] == "undetermined" and "a function that calls no tool leaves no row of its own" in pure["why"]
    # Where the program that ran makes no call that leads to it, the source shows that it did not run.
    assert Reader({**defined, "tool_calls": 0}, set()).entry_execution(state, "steady", "r1") == {"state": "not_executed", "why": "the program that ran makes no call that leads to it", "implementation": "aa"}
    assert Reader({"defined_in_the_package": False}, set()).entry_execution(state, "steady", "r1")["why"] == "the package that ran defines no function of that name"
    assert Reader({**defined, "tool_calls": 0, "calls_with_an_origin": 0}, {"steady"}).entry_execution(state, "steady", "r1")["why"].startswith("the record names no call stack")
    # An entry of the catalog is executed by the planner, whose rows hold every step: a step of it is observed, and none is not executed.
    assert Reader({}, set(), {"shared_one": {"executed": 1}}).entry_execution(state, "shared_one", "r1")["state"] == "observed"
    assert Reader({}, set(), {"shared_one": {"executed": 0}}).entry_execution(state, "shared_one", "r1")["state"] == "not_executed"
    assert Reader(defined, set()).entry_execution(state, "steady", "r2")["state"] is None and Reader(defined, set()).entry_execution(state, "steady", None)["state"] is None
    shown = Reader({**defined, "tool_calls": 0}, {"count_down"}).trace_shows(state, "count_down", ["r1", "r9"])
    assert [(item["run"], item["state"]) for item in shown] == [("r1", "undetermined"), ("r9", None)]


def test_questions_and_episodes_are_counted_by_one_rule_and_a_retest_that_ends_before_any_run_uses_no_question(tmp_path):
    (tmp_path / "proposals").mkdir()
    (tmp_path / "proposals" / "0101.json").write_text(json.dumps({"question": "does it hold?", "assumption": "a", "exercises": ["act"], "predicts": [], "retests": "q1"}))
    (tmp_path / "proposals" / "0102.json").write_text(json.dumps({"question": "and here?", "assumption": "a", "exercises": ["act"], "predicts": []}))
    host = Host(cycle=tmp_path)
    trial = lambda valid: {"kind": "trial", "valid": valid, "task": "t1"}  # noqa: E731
    state = {"passes": 1, "judged_pass": 1, "runs": {"p-d01-0078": trial(False), "p-d01-0078-r2": trial(True), "p-d51-0078": {"kind": "baseline", "valid": True, "task": "t1"}}}
    book = host.five_book(state)
    book["questions"].append({"name": "q1", "session": "0100", "retest_of": None, "open": True, "trials": {"near": "d01"}})
    pair = {"id": "pair-0101", "proposer": "0101", "for_check": None, "attempts": [], "selections": [{"n": 1}, {"n": 2}], "status": "awaiting_qualification"}
    book["pairs"].append(pair)
    host.pair_unanswered(state, pair, why="the looks do not establish the conditions")
    # A retest of the open question q1 that ended before any run: it is told as a retest, the question it retests is marked, and no question of the task is used.
    assert state["passes"] == 1 and book["questions"][0]["retested"] == "0101" and (book["questions"][1]["retest_of"], book["questions"][1]["trials"]) == ("q1", {})
    told = next(entry for entry in host.logged if entry["step"] == "pair_unanswered")
    assert (told["counts_as_a_question_of_the_task"], told["retest_of"], told["trials_executed"], len(told["selections"])) == (False, "q1", 0, 2)
    counted = host.question_counts(state)
    assert (counted["asked"], counted["left"], counted["the_driver_counts"], counted["unanswered"], counted["retests_of_an_open_question"], counted["retests_unanswered"]) == (1, 1, 1, 0, 1, 1)
    # One attempt left a record that is not valid and the attempt made again is valid: one trial executed, two episodes attempted.
    assert (counted["trials_executed"], counted["episodes_attempted"], counted["episodes_not_valid"]) == (1, 2, 1)
    # A new question that ends before any run counts once, and then no question is left.
    other = {"id": "pair-0102", "proposer": "0102", "for_check": None, "attempts": [], "selections": [{"n": 1}], "status": "awaiting_qualification"}
    book["pairs"].append(other)
    host.pair_unanswered(state, other, why="no start shows it")
    counted = host.question_counts(state)
    assert state["passes"] == 2 and (counted["asked"], counted["left"], counted["unanswered"], counted["answered_by_a_run"], counted["retests_unanswered"]) == (2, 0, 1, 1, 1)
    assert host.logged[-1]["counts_as_a_question_of_the_task"] is True and host.logged[-1]["retest_of"] is None


def test_the_hosts_check_is_told_by_version_and_an_earlier_failure_stays_with_its_version():
    run = lambda session, kind="test": {"session": session, "package": "p-L0", "cases": "dev", "case": "d53", "task": "t1", "valid": True, "kind": kind}  # noqa: E731
    state = {"part": "0079", "published": "L0", "runs": {"p-d53-0078": run("0078", "ordinary"), "p-d53-0079": run("0079")}, "quality": {"answers": {"p-d53-0079": {"1": "violated", "2": "met"}}}}
    failing = ["task_not_completed"]

    class Checked(Host):
        def traces(self, state: Any, runs: Any) -> dict[str, Any]:
            return {name: {"completed": not self.signs.get(name), "contradicted": False} for name in runs}

    host = Checked(signs={"p-d53-0078": failing, "p-d53-0079": failing})
    book = host.five_book(state)
    book["challenge"]["revisions"] = 2      # no revision of the Proposer's phase is left
    book["ordinary"] = {"start": "d53", "program": "0078", "run": "p-d53-0078", "judged": True, "signs": failing, "reruns": [{"program": "0079", "parent": "0078", "planned": "p-d53-0079", "read": False}]}
    host.ordinary_reruns_read(state)
    still = book["ordinary"]["still_fails"]
    assert still["program"] == "0079" and still["fails"] == ["the task was not completed at the end", "principle 1 was answered `violated`"] and book["ordinary"]["exhausted"] == [still]
    told = host.ordinary_report(state)
    assert told["unresolved"] is True and told["the_version_that_runs_now"]["program"] == "0079" and [item["program"] for item in told["by_version"]] == ["0078", "0079"]
    # A later authorized version, after a counterexample found late, completes the same start: the earlier failure stays with its version, and the final version's result is told as such.
    state["part"] = "0085"
    state["runs"]["p-d53-0085"] = run("0085")
    book["late"]["retest"] = {"session": "0085"}
    book["ordinary"]["reruns"].append({"program": "0085", "parent": "0079", "planned": "p-d53-0085", "late": True, "read": False})
    host.ordinary_reruns_read(state)
    assert book["ordinary"]["still_fails"] is None and book["ordinary"]["exhausted"][0]["program"] == "0079" and book["ordinary"]["resolved_by"] == {"program": "0085", "run": "p-d53-0085", "after": ["0079"]}
    passed = next(entry for entry in host.logged if entry["step"] == "ordinary_later_version_passes")
    assert passed["program"] == "0085" and passed["earlier_failures"][0]["program"] == "0079" and passed["earlier_failures"][0]["run"] == "p-d53-0079"
    told = host.ordinary_report(state)
    assert told["unresolved"] is False and told["the_version_that_runs_now"] == {"program": "0085", "run": "p-d53-0085", "valid": True, "library": "p-L0", "signs": [], "fails": [], "revises": "0079", "counts_as_a_further_run": False}
    assert [item["program"] for item in told["exhausted"]] == ["0079"] and told["by_version"][1]["fails"] == ["the task was not completed at the end", "principle 1 was answered `violated`"]
    # A version that was not run from the start is told as not checked, and nothing is said of it as resolved or not.
    state["part"] = "0090"
    assert host.ordinary_report(state)["unresolved"] is None and host.ordinary_report(state)["the_version_that_runs_now"]["run_from_the_ordinary_start"] is None


def test_the_curators_sessions_are_counted_in_one_place_and_a_correction_of_the_cases_uses_none():
    host = Host()
    state = {"sessions": {"curator": ["0104", "0105", "0106"]}, "starts_corrections": ["0105"]}
    counted = Core.curator_sessions(host, state)
    assert (counted["registered"], counted["opened"], counted["corrections_of_the_cases_that_use_none"], counted["used"], counted["left"], counted["correction_of_the_cases_due"]) == (3, 3, 1, 2, 1, False)
    # A hand-over named a case that is not eligible and its correction is not opened yet: it is due, whatever is left.
    due = {"sessions": {"curator": ["0104", "0105", "0106"]}, "last_refused": {"role": "curator", "session": "0106", "starts_only": True}}
    assert Core.curator_sessions(host, due)["left"] == 0 and Core.curator_sessions(host, due)["correction_of_the_cases_due"] is True
    assert Core.curator_sessions(host, {**due, "open_session": {"session": "0107"}})["correction_of_the_cases_due"] is False


def test_a_verdict_carried_from_an_earlier_cycle_is_the_curators_and_no_actors():
    host = Host()
    state = {"quality": {"answers": {"old-run": {"1": "met", "2": "violated"}, "own-run": {"1": "met", "2": "met"}}, "carried": {"old-run": "p0"}}}
    names = {"old-run": "d51-0050", "own-run": "d51-0078"}
    assert [(item["run"], item["answer"]) for item in Core.answers_for(host, state, names)] == [("d51-0050", "met"), ("d51-0050", "violated"), ("d51-0078", "met"), ("d51-0078", "met")]
    assert [item["run"] for item in Core.answers_for(host, state, names, carried=False)] == ["d51-0078", "d51-0078"]
    # A carried verdict that this cycle's own rule has answered as well is a verdict of this cycle too.
    state["quality"]["answered_here"] = {"old-run": ["2"]}
    assert [(item["run"], item["principle"]) for item in Core.answers_for(host, state, names, carried=False)] == [("d51-0050", 2), ("d51-0078", 1), ("d51-0078", 2)]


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


def test_a_session_that_corrects_the_cases_alone_is_run_and_charged_like_any_session_of_the_curator(monkeypatch):
    # The correction uses none of the role's sessions; what it costs is charged all the same, against the estimate of a correction.
    from friday_agent import learning_cycle

    seen: dict[str, Any] = {}

    class Stub:
        third = True

        def reg(self) -> dict[str, Any]:
            return {"estimates_tokens": {"curator": 800_000, "curator_return": 600_000, "correction": 200_000}, "wall_clock_s": {"curator": 5400}}

        def handover(self, session: str) -> dict[str, Any]:
            return {"trigger": "review_of_a_task", "refusals_told": ["check `hold-1`: `t1`/`d54` is not eligible for a replacement check"], "starts_only": True}

        def ledger(self) -> str:
            return "the ledger of the cycle"

        def where(self) -> str:
            return "places"

        def campaign(self) -> dict[str, Any]:
            return {}

        def stop_margin(self, kind: str) -> int:
            return 7

        def account(self) -> str:
            return "pilot-35"

    def ran(where: Any, campaign: Any, **told: Any) -> dict[str, Any]:
        seen.update(told)
        return {"session": told["session"], "role": told["role"], "status": "ok"}

    monkeypatch.setattr(learning_cycle, "run_role", ran)
    told = Core.session_run(Stub(), "curator", "0105")
    assert told["status"] == "ok" and (seen["ledger"], seen["estimate_tokens"], seen["account"], seen["role"], seen["session"]) == ("the ledger of the cycle", 200_000, "pilot-35", "curator", "0105")

