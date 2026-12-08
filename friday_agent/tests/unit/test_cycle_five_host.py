"""The host's rules of the fifth version of the cycle's harness, on a stand-in host (framework 0.43.2, amended by 0.43.3 and 0.44.0).

The steps of a cycle are walked through the driver by the host-side acceptance. These tests hold the rules whose order
matters and that no other unit test reads: where a counterexample to a program as it was frozen goes, which runs a
revision made while the Proposer's questions are put is run from, and (0.43.3, PROJECT.md D113) the one order of
recording, the run that called a revision, the one reading of a matched start, the library behind an eligible start,
the one count of questions and episodes, the one count of the Curator's sessions, and who is given a carried verdict.
Framework 0.44.0 (PROJECT.md D114): every failure that called a revision is handed; a retest belongs to its question;
what a revision did in the scenes of a pair is told for its own version; and what the host's record of a run's calls
into the library shows of an entry.
"""
from __future__ import annotations

import json
from typing import Any

from friday_agent import cycle_five, library, skill_package
from friday_agent.cycle_core import Core
from friday_agent.cycle_five_host import FiveCore

OBSERVED = {"state": "observed", "why": "1 tool call(s) of the run were made with it on the call stack", "implementation": "aa"}


class Host(FiveCore):
    """A stand-in for the host of one cycle: the registration's terms, a record that keeps its lines, and nothing that runs."""

    task, tag = "t1", "p"

    def __init__(self, package: Any = None, *, done: Any = None, shows: Any = None, signs: Any = None, uses: Any = None, cycle: Any = None, calls: Any = None, **terms: Any) -> None:
        self.logged: list[dict[str, Any]] = []
        self.package, self.terms, self.cycle = package, terms, cycle
        self.done, self.shows, self.signs, self.uses, self.calls = dict(done or {}), dict(shows or {}), dict(signs or {}), dict(uses or {}), dict(calls or {})

    def calls_record(self, run: str) -> dict[str, Any]:
        return {"rows": self.calls.get(run), "source": None}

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


def test_a_start_is_eligible_by_a_run_that_ran_with_what_the_program_takes_from_the_library_now(monkeypatch):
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
    # Framework 0.44.0: a function the host recorded an entry into in a run was behind that run, whatever the reading of the source lists.
    # It is compared with the code the published package holds under its name: here that package no longer defines it.
    rows = [{"kind": "asked", "functions": [{"function": "count_down", "line": 2, "part": "package/steady.py"}]}, {"kind": "watching", "functions": 1},
            {"kind": "entered", "n": 1, "function": "count_down", "line": 2, "by": [["acc", 9]], "calls_served_before": 0}, {"kind": "returned", "n": 1, "type": "int", "value": 0}, {"kind": "end", "entries": {"count_down:2": 1}, "rows_at_most": 64}]
    entered = Host(uses={"p-L0": {"steady": "aa"}, "p-L1": {"steady": "aa"}}, calls={"r-other": rows})
    monkeypatch.setattr(library, "package_functions", lambda package: {"count_down": {"file": "steady.py"}} if package == "then" else {})
    monkeypatch.setattr(library, "function_sha256", lambda package, name: "dd")
    entered.package_dir = lambda label: "then" if label == "p-L1" else "now"
    assert entered.case_runs(state, "t1", "d53")["differs"] == {"r-other": ["count_down"]} and sorted(entered.eligible_starts(state)["t1"]) == ["d51"]
    # The first run is named, and that the newest of the applicable runs did not qualify is said beside it.
    state["quality"]["answers"]["r-new"]["2"] = "violated"
    assert same.eligible_starts(state)["t1"]["d51"] == {"run": "r-old", "source": "a development run on record; the newest run of the same program from it, `r-new`, did not"}
    assert host.missing_evidence(state, "t1", "d51") == "in the newest run of the program of `t1` as it is frozen from it (`r-new`), principle 2 was answered `violated`"


def _rows(*entered: tuple[str, int, Any], watched: tuple[tuple[str, int], ...] = (("steady", 2), ("count_down", 6)), complete: bool = True) -> list[dict[str, Any]]:
    """The rows of a host's record of calls: the functions watched, each entry (function, line, what came back), and the end when the watch ran to it."""
    rows: list[dict[str, Any]] = [{"kind": "asked", "functions": [{"function": name, "line": line, "part": "package/steady.py"} for name, line in watched]}, {"kind": "watching", "functions": len(watched)}]
    counts: dict[str, int] = {}
    for number, (name, line, value) in enumerate(entered, start=1):
        rows.append({"kind": "entered", "n": number, "function": name, "line": line, "by": [["acc_count", 88]], "calls_served_before": 3, "under": {"skill": "act", "index": 1}})
        rows.append({"kind": "raised", "n": number, "exception": "ValueError"} if value is ValueError else {"kind": "returned", "n": number, "type": type(value).__name__, "value": value})
        counts[f"{name}:{line}"] = counts.get(f"{name}:{line}", 0) + 1
    return [*rows, *([{"kind": "end", "entries": counts, "rows_at_most": 64}] if complete else [])]


def test_what_the_records_of_a_run_show_of_an_entry_is_observed_not_executed_or_undetermined(monkeypatch):
    class Reader(Host):
        entry_execution = FiveCore.entry_execution

        def __init__(self, use: dict[str, Any], skills: dict[str, Any] | None = None, rows: Any = None) -> None:
            super().__init__(package="a package", calls={"r1": rows} if rows is not None else {})
            self.use, self.skills = use, skills or {}

        def function_use(self, run: str, info: Any, entry: str) -> dict[str, Any]:
            return dict(self.use)

        def traces(self, state: Any, runs: Any) -> dict[str, Any]:
            return {run: {"skills": self.skills, "implementations": {"shared_one": "cc"}} for run in runs}

    monkeypatch.setattr(skill_package, "shared_entries", lambda package: {"shared_one": {"execute": "steady"}})
    state = {"runs": {"r1": {"session": "0083", "package": "p-c1", "valid": True}, "r2": {"session": "0083", "package": "p-c1", "valid": False}}}
    defined = {"defined_in_the_package": True, "implementation_sha256": "aa", "calls_with_an_origin": 160, "file": "steady.py"}
    # A run made before the host kept its record of calls: a tool call with the function on the call stack shows it, and nothing else shows either way.
    assert Reader({**defined, "tool_calls": 2}).entry_execution(state, "steady", "r1") == {"state": "observed", "why": "2 tool call(s) of the run were made with it on the call stack", "implementation": "aa", "tool_calls": 2, "by_the_record_of": "tool_calls"}
    older = Reader({**defined, "tool_calls": 0}).entry_execution(state, "count_down", "r1")
    assert older["state"] == "undetermined" and older["why"].startswith("that run has no record of the calls into the library (it was made before the host kept one)")
    # 0.43.3 said `not_executed` here whenever a reading of the source found no call by the function's name; a call through another name is no such call.
    assert "a reading of the source that finds no call by its name does not show that it never ran" in older["why"]
    assert Reader({"defined_in_the_package": False}).entry_execution(state, "steady", "r1")["why"] == "the package that ran defines no function of that name"
    # With the host's record: an entry into the code is observed, whether it returned or was left by an exception, and whether or not a tool was called.
    pure = Reader({**defined, "tool_calls": 0}, rows=_rows(("count_down", 6, 0))).entry_execution(state, "count_down", "r1")
    assert (pure["state"], pure["entries"], pure["by_the_record_of"]) == ("observed", 1, "calls") and pure["why"] == "the host recorded 1 entry into its code in the package"
    assert (pure["calls"][0]["caller"]["function"], pure["calls"][0]["value"], pure["calls"][0]["under"]) == ("acc_count", 0, {"skill": "act", "index": 1})
    raised = Reader({**defined, "tool_calls": 0}, rows=_rows(("count_down", 6, ValueError))).entry_execution(state, "count_down", "r1")
    assert raised["state"] == "observed" and (raised["calls"][0]["ended"], raised["calls"][0]["exception"]) == ("raised", "ValueError")
    # A record that was on until the program ended and holds no entry into it is confirmed non-execution; one that stops before the end is not.
    none = Reader({**defined, "tool_calls": 0}, rows=_rows(("steady", 2, 1))).entry_execution(state, "count_down", "r1")
    assert none["state"] == "not_executed" and none["why"] == "the host watched its code in the package from before the program was loaded until it ended, and recorded no entry into it"
    cut = Reader({**defined, "tool_calls": 0}, rows=_rows(("steady", 2, 1), complete=False)).entry_execution(state, "count_down", "r1")
    assert cut["state"] == "undetermined" and "the record of that run's calls stops before the program ended" in cut["why"]
    # Only the code in the package's file counts: a function of that name that the host did not watch there is no entry of this one.
    other = Reader({**defined, "tool_calls": 0, "file": "other.py"}, rows=_rows(("count_down", 6, 0))).entry_execution(state, "count_down", "r1")
    assert other["state"] == "undetermined" and "was not among those the host watched" in other["why"]
    # An entry of the catalog is executed by the planner, whose rows hold every step; an entry into a function it names that no step explains is told as that.
    assert Reader({}, {"shared_one": {"executed": 1}}).entry_execution(state, "shared_one", "r1")["state"] == "observed"
    assert Reader({}, {"shared_one": {"executed": 0}}).entry_execution(state, "shared_one", "r1")["state"] == "not_executed"
    direct = Reader({}, {"shared_one": {"executed": 0}}, rows=_rows(("steady", 2, 1))).entry_execution(state, "shared_one", "r1")
    assert direct["state"] == "observed" and "code of the program called them itself" in direct["why"] and direct["entries"] == 1
    assert Reader(defined).entry_execution(state, "steady", "r2")["state"] is None and Reader(defined).entry_execution(state, "steady", None)["state"] is None
    shown = Reader({**defined, "tool_calls": 0}).trace_shows(state, "count_down", ["r1", "r9"])
    assert [(item["run"], item["state"]) for item in shown] == [("r1", "undetermined"), ("r9", None)]


def test_questions_and_episodes_are_counted_by_one_rule_and_a_retest_that_ends_before_any_run_uses_no_question(tmp_path):
    (tmp_path / "proposals").mkdir()
    (tmp_path / "proposals" / "0101.json").write_text(json.dumps({"question": "does it hold?", "assumption": "a", "exercises": ["act"], "predicts": [], "retests": "q1"}))
    (tmp_path / "proposals" / "0102.json").write_text(json.dumps({"question": "and here?", "assumption": "a", "exercises": ["act"], "predicts": []}))
    host = Host(cycle=tmp_path)
    trial = lambda valid, handed="d01": {"kind": "trial", "valid": valid, "task": "t1", "handed_case": handed}  # noqa: E731
    state = {"passes": 1, "judged_pass": 1, "trials": {"d01": {}, "d02": {}}, "runs": {"p-d01-0078": trial(False), "p-d01-0078-r2": trial(True), "p-d51-0078": {"kind": "baseline", "valid": True, "task": "t1"}}}
    book = host.five_book(state)
    book["questions"].append({"name": "q1", "session": "0100", "retest_of": None, "open": True, "trials": {"near": "d01"}})
    pair = {"id": "pair-0101", "proposer": "0101", "for_check": None, "attempts": [], "selections": [{"n": 1}, {"n": 2}], "status": "awaiting_qualification"}
    book["pairs"].append(pair)
    host.pair_unanswered(state, pair, why="the looks do not establish the conditions")
    # A retest of the open question q1 that ended before any run: it is told as a retest, the question it retests is marked, and no question of the task is used.
    assert state["passes"] == 1 and book["questions"][0]["retested"] == "0101" and (book["questions"][1]["retest_of"], book["questions"][1]["trials"]) == ("q1", {})
    # Framework 0.44.0: the retest is named after its question, belongs to it, and is itself no question that can be tested again.
    assert book["questions"][1]["name"] == "q1-retest" and host.retestable(state) == [] and host.question_name(state, None) == "q2"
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
    assert host.logged[-1]["counts_as_a_question_of_the_task"] is True and host.logged[-1]["retest_of"] is None and book["questions"][2]["name"] == "q2"
    # Framework 0.44.0 (PROJECT.md D114): "zero valid trials cannot count as a question answered by a run". A question whose only attempts left
    # records that are not valid is asked, costs its episodes, and is answered by none; 0.43.3 counted it as answered because its trials were scheduled.
    book["questions"].append({"name": "q3", "session": "0103", "retest_of": None, "open": False, "trials": {"far": "d02"}})
    state["runs"].update({"p-d02-0078": trial(False, "d02"), "p-d02-0078-r2": trial(False, "d02")})
    counted = host.question_counts(state)
    assert (counted["asked"], counted["answered_by_a_run"], counted["asked_with_no_valid_trial"], counted["trials_executed"], counted["episodes_attempted"], counted["episodes_not_valid"]) == (3, 1, 1, 1, 4, 3)
    assert counted["still_open"] == ["q1"] and counted["retest_used_for"] == ["q1"] and counted["retest_left_for"] == []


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



# ----------------------------------------------------------------------------------- framework 0.44.0 (PROJECT.md D114)
def test_every_failure_that_called_a_revision_is_handed_and_each_counterexample_is_read_with_its_own_run():
    run = lambda session, case="d53", kind="check", **more: {"session": session, "package": "p-L0", "cases": "dev", "case": case, "task": "t1", "valid": True, "kind": kind, "handed_as": f"{case}-{session}", **more}  # noqa: E731
    # Two checks of the Curator made the same frozen program fail from d53, after it had completed that start.
    state = {"part": "0078", "published": "L0", "trials": {}, "run_order": ["p-d51-0078", "p-d53-0078", "p-a-hold-t1-d51-p", "p-a-hold-t1-d53-p", "p-b-hold-t1-d53-p"],
             "runs": {"p-a-hold-t1-d51-p": run("0078", case="d51"), "p-a-hold-t1-d53-p": run("0078"), "p-b-hold-t1-d53-p": run("0078"), "p-d51-0078": run("0078", case="d51", kind="baseline"), "p-d53-0078": run("0078", kind="ordinary")}}
    failures = ["p-a-hold-t1-d53-p", "p-b-hold-t1-d53-p"]
    host = Host(signs={name: ["task_not_completed"] for name in failures})
    handed, said = host.five_handed(state, failures, every_start=True, triggers=failures)
    # 0.43.3 handed the later failure alone, with the earlier success beside it.
    assert handed == ["p-d53-0078", "p-a-hold-t1-d51-p", "p-a-hold-t1-d53-p", "p-b-hold-t1-d53-p"]
    assert said == {"p-a-hold-t1-d53-p": {"name": "d53-0078"}, "p-b-hold-t1-d53-p": {"name": "d53-0078-2", "again": "p-a-hold-t1-d53-p"}, "p-d53-0078": {"name": "d53-0078-before", "beside": "p-a-hold-t1-d53-p"}}
    names = {name: (said.get(name) or {}).get("name") or state["runs"][name]["handed_as"] for name in handed}
    assert len(set(names.values())) == len(names)      # no two records under one name
    state["unseen"] = list(failures)
    state["open_session"] = {"session": "0080", "names": names, "called_by": failures, "beside": {"p-d53-0078": "p-a-hold-t1-d53-p"}}
    late = host.five_book(state)["late"]
    late["found"] = [{"run": name, "start": "d53", "check": name.split("-t1-")[0][2:], "completed_before": "p-d53-0078"} for name in failures]
    late["pending"] = list(failures)
    host.late_revised(state, session="0080", why=None, label="p-L0", parent="0078", tests=[("d53", "dev", "d53"), ("d51", "dev", "d51")])
    first, second = (entry["revision"]["given"] for entry in late["found"])
    assert first == [{"run": "p-a-hold-t1-d53-p", "name": "d53-0078", "called": True}, {"run": "p-b-hold-t1-d53-p", "name": "d53-0078-2", "called": True, "another_failure_from_this_start": True},
                     {"run": "p-d53-0078", "name": "d53-0078-before", "beside": True}]
    assert [item["run"] for item in second] == ["p-b-hold-t1-d53-p", "p-a-hold-t1-d53-p", "p-d53-0078"] and second[0] == {"run": "p-b-hold-t1-d53-p", "name": "d53-0078-2", "called": True}
    # One run of the revision from the shared start serves both failures; each counterexample keeps its own failing run as the run before.
    state["runs"].update({"p-d53-0080": run("0080", kind="test"), "p-d51-0080": run("0080", case="d51", kind="test")})
    state["run_order"] += ["p-d51-0080", "p-d53-0080"]
    state["to_run"], state["quality"] = [], {"answers": {}}
    host.late_tested(state)
    befores = [next(side for side in entry["sides"] if side["start"] == "d53")["before"]["run"] for entry in late["found"]]
    afters = {next(side for side in entry["sides"] if side["start"] == "d53")["after"]["run"] for entry in late["found"]}
    assert befores == failures and afters == {"p-d53-0080"}      # 0.43.3 told both against the later failure
    side = next(side for side in late["found"][0]["sides"] if side["start"] == "d53")
    assert side["failures_from_this_start"] == failures and side["one_retest_serves_them"] is True and side["completed_before"]["run"] == "p-d53-0078"
    logged = next(entry for entry in host.logged if entry["step"] == "late_revision_tested")
    assert logged["starts"][0]["failures_that_called_the_revision"] == failures and [item["run"] for item in logged["counterexamples"]] == failures
    assert "one run of the revision from a start serves every failure that called for it from that start" in logged["what"]


def test_what_a_revision_did_in_the_scenes_of_a_pair_is_told_for_its_own_version_and_no_run_is_added(monkeypatch):
    def run(session: str, handed: str, kind: str, valid: bool = True) -> dict[str, Any]:
        return {"session": session, "package": "p-L0", "cases": "p-0101", "case": handed, "task": "t1", "valid": valid, "kind": kind, "handed_case": handed, "handed_as": handed}

    def told_of(self: Any, state: Any, name: str) -> dict[str, Any]:
        return {"run": name, "completed": True, "quality": {"1": "met", "2": "met"}, "executed": ["act"], "control_steps": 10, "program": state["runs"][name]["session"]}

    monkeypatch.setattr(Host, "run_told", told_of, raising=False)
    pair = {"id": "pair-0101", "proposer": "0101", "for_check": None, "status": cycle_five.PAIR_STATES[2], "scenes": {"far": {"kind": "control"}, "near": {"kind": "case"}},
            "frozen": {"program": "0078", "library": "L0", "trials": {"far": "d01", "near": "d02"}}}
    # The pair ran with the program 0078. Its challenge failed, the Actor revised (0102), and the revision was rerun from both scenes: two retests of that revision.
    state = {"part": "0102", "published": "L0", "trials": {"d01": {}, "d02": {}}, "to_run": [], "run_order": ["p-d01-0078", "p-d02-0078", "p-d01-0102", "p-d02-0102"],
             "runs": {"p-d01-0078": run("0078", "d01", "trial"), "p-d02-0078": run("0078", "d02", "trial"), "p-d01-0102": run("0102", "d01", "test"), "p-d02-0102": run("0102", "d02", "test")}}
    host = Host()
    host.five_book(state)["pairs"].append(pair)
    host.pairs_revised_read(state)
    told = pair["revised"][0]
    assert (told["program"], told["the_pair_was_frozen_with"], told["comparison"], told["runs_added_to_complete_the_pair"]) == ("0102", "0078", "read", 0)
    assert told["runs_of_the_revision"] == {"far": "p-d01-0102", "near": "p-d02-0102"} and told["runs_of_the_pair"] == {"far": "p-d01-0078", "near": "p-d02-0078"}      # each run stays with the version that made it
    assert told["each_run_of_the_revision_is"].startswith("a retest of a revision by the Actor") and told["reading"]["trials"] == {"far": "p-d01-0102", "near": "p-d02-0102"}
    # A later revision that was rerun from the challenge scene alone: its comparison is unanswered, and nothing is scheduled to complete it.
    state["runs"]["p-d02-0103"] = run("0103", "d02", "test")
    state["runs"]["p-d01-0103"] = run("0103", "d01", "test", valid=False)
    state["run_order"] += ["p-d02-0103", "p-d01-0103"]
    host.pairs_revised_read(state)
    assert [item["program"] for item in pair["revised"]] == ["0102", "0103"] and state["to_run"] == []      # once for a revision
    later = pair["revised"][1]
    assert (later["comparison"], later["lacking"], later["runs_of_the_revision"]) == ("unanswered", ["far"], {"far": None, "near": "p-d02-0103"})
    assert later["why"] == ("no valid run of this revision is on record from the scene of `far` (control), under the pair's name for it or under another: "
                            "the run of the pair from it is of the version before, and no run is added to complete the pair")
    assert later["cited"] == {} and told["cited"] == {}
    assert [entry["comparison"] for entry in host.logged if entry["step"] == "pair_revised_read"] == ["read", "unanswered"]
    # A retest of a revision from the scene of a trial is counted as that, and as no trial of the Proposer.
    host.pilot_book(state)["questions"].append({"name": "q1", "session": "0101", "retest_of": None, "open": False, "trials": {"far": "d01", "near": "d02"}, "pair": "pair-0101"})
    state["passes"] = 1
    counted = host.question_counts(state)
    assert (counted["trials_executed"], counted["episodes_attempted"], counted["repair_retests_from_a_scene_of_a_trial"]) == (2, 2, {"valid": 3, "attempted": 4})


def test_a_retest_of_the_same_revision_from_the_same_scene_is_read_in_the_place_of_a_run_under_the_pairs_name(monkeypatch):
    # Framework 0.45.0 (PROJECT.md D115). The control of the pair is the development start d53 as it is, which the pair calls d01; its challenge is a
    # scene the host made from d51 by a placement, which the pair calls d02.
    def run(session: str, kind: str, *, cases: str, case: str, handed: str | None, valid: bool = True, package: str = "p-L0") -> dict[str, Any]:
        return {"session": session, "package": package, "cases": cases, "case": case, "task": "t1", "valid": valid, "kind": kind, "handed_case": handed, "handed_as": handed or case}

    def told_of(self: Any, state: Any, name: str) -> dict[str, Any]:
        return {"run": name, "completed": True, "quality": {"1": "met", "2": "met"}, "executed": ["act"], "control_steps": 10, "program": state["runs"][name]["session"]}

    monkeypatch.setattr(Host, "run_told", told_of, raising=False)
    trials = {"d01": {"task": "t1", "start": "d53", "operations": [], "scene": None, "cases": "p-0101", "case": "d01", "kind": "control"},
              "d02": {"task": "t1", "start": "d51", "operations": [{"place": "bowl"}], "scene": {"sha256": "ab"}, "cases": "p-0101-a1", "case": "moved", "kind": "case"}}
    pair = {"id": "pair-0101", "proposer": "0101", "for_check": None, "status": cycle_five.PAIR_STATES[2], "scenes": {"far": {"kind": "control"}, "near": {"kind": "case"}},
            "frozen": {"program": "0078", "library": "L0", "trials": {"far": "d01", "near": "d02"}}}
    native, made = {"cases": "p-0101", "case": "d01", "handed": "d01"}, {"cases": "p-0101-a1", "case": "moved", "handed": "d02"}
    state = {"part": "0102", "published": "L0", "trials": trials, "to_run": [],
             "runs": {"p-d01-0078": run("0078", "trial", **native), "p-d02-0078": run("0078", "trial", **made),
                      # The revision 0102: its run under the pair's name for the control left no valid record; its retest from d53, made under that start's own name, is valid.
                      "p-d02-0102": run("0102", "test", **made), "p-d01-0102": run("0102", "test", **native, valid=False), "p-d53-0102": run("0102", "test", cases="dev", case="d53", handed="d53"),
                      "p-d51-0102": run("0102", "test", cases="dev", case="d51", handed="d51")}}
    state["run_order"] = list(state["runs"])
    host = Host()
    assert host.trial_scene_key(state, "d01") == ("t1", "start", "d53") == host.scene_key(state, "p-d53-0102") and host.trial_scene_key(state, "d02") == ("t1", "p-0101-a1", "moved") and host.trial_scene_key(state, "d09") is None
    host.five_book(state)["pairs"].append(pair)
    host.pairs_revised_read(state)
    told = pair["revised"][0]
    assert (told["comparison"], told["runs_of_the_revision"], told["runs_added_to_complete_the_pair"]) == ("read", {"far": "p-d53-0102", "near": "p-d02-0102"}, 0)      # 0.44.0: `unanswered`, lacking the control
    assert told["cited"] == {"far": {"run": "p-d53-0102", "its_name": "d53", "it_is": "a retest of a revision by the Actor (a regression from a start the version before had run from)",
                                     "matches": {"program": "0102", "library": "p-L0", "scene": ["t1", "start", "d53"]}, "as": "the revised control", "counted": "once, as the Actor's retest it is", "proposer_allowance_used_or_restored": 0}}
    assert told["runs_of_the_pair"] == {"far": "p-d01-0078", "near": "p-d02-0078"} and told["scenes"] == {"far": ["t1", "start", "d53"], "near": ["t1", "p-0101-a1", "moved"]}
    logged = [entry for entry in host.logged if entry["step"] == "pair_revised_read"][-1]
    assert logged["cited"]["far"]["run"] == "p-d53-0102" and "uses or restores no question, retest or trial of the Proposer" in logged["what"] and state["to_run"] == []
    # The retest from the start the challenge scene was made from has the same seed and not the same scene: with a thing placed, the placement is part of the scene.
    state["runs"].update({"p-d01-0103": run("0103", "test", **native), "p-d02-0103": run("0103", "test", **made, valid=False), "p-d51-0103": run("0103", "test", cases="dev", case="d51", handed="d51")})
    state["run_order"] = list(state["runs"])
    host.pairs_revised_read(state)
    later = pair["revised"][1]
    assert (later["program"], later["comparison"], later["lacking"], later["cited"]) == ("0103", "unanswered", ["near"], {}) and later["runs_of_the_revision"] == {"far": "p-d01-0103", "near": None}
    # A retest that ran with another library than the revision's run from the other scene is no run of the same frozen program and library.
    state["runs"].update({"p-d02-0104": run("0104", "test", **made), "p-d01-0104": run("0104", "test", **native, valid=False), "p-d53-0104": run("0104", "test", cases="dev", case="d53", handed="d53", package="p-c9")})
    state["run_order"] = list(state["runs"])
    host.pairs_revised_read(state)
    assert (pair["revised"][2]["program"], pair["revised"][2]["comparison"], pair["revised"][2]["cited"]) == ("0104", "unanswered", {})
    # Where the run under the pair's name is valid, it is the one that is read, and the retest from the same start is named beside it.
    state["runs"].update({"p-d02-0105": run("0105", "test", **made), "p-d01-0105": run("0105", "test", **native), "p-d53-0105": run("0105", "test", cases="dev", case="d53", handed="d53")})
    state["run_order"] = list(state["runs"])
    host.pairs_revised_read(state)
    last = pair["revised"][3]
    assert (last["runs_of_the_revision"], last["cited"], last["other_runs_of_the_revision_from_these_scenes"]) == ({"far": "p-d01-0105", "near": "p-d02-0105"}, {}, {"far": ["p-d53-0105"]})


def test_a_run_is_told_with_the_program_and_the_library_that_ran_from_the_record_of_its_own_session(tmp_path):
    # Framework 0.45.0 (PROJECT.md D115): what ran in a run is read from the record of the session that wrote it, the same in every cycle.
    host = Host()
    host.dev, host.host = tmp_path / "dev", tmp_path
    for session, told in (("0081", {"scope": "independent_preparation_without_target_task_feedback", "package": {"label": "p-L0"}}),
                          ("0084", {"scope": "adaptation_of_a_task_part_to_a_candidate_of_the_library", "package": {"label": "p-c1"}, "previous": str(tmp_path / "dev" / "0081" / "actor_out")}),
                          ("0084xab", {"scope": "task_part_with_a_version_of_the_library", "parent_session": "0084", "package": {"label": "p-c2"}})):
        (host.dev / session).mkdir(parents=True)
        (host.dev / session / "handover.json").write_text(json.dumps(told))
    host.earlier_cycles = lambda: []      # type: ignore[method-assign]
    assert host.program_origin("0081") == {"session": "0081", "is": "program", "adapted_to": None, "copied_from": None}
    assert host.program_origin("0084xab") == {"session": "0084", "is": "copy", "adapted_to": "p-c1", "copied_from": "0081"}      # the files that ran are those of the session it holds unchanged
    state = {"packages": {"L0": "p-L0", "L1": "p-c2"}, "trials": {"d01": {"start": "d53", "operations": [], "scene": None, "kind": "control"}},
             "pilot": {"ordinary": {"start": "d53"}},
             "curation": {"results": {"hold-1": {"skill": "steady", "runs": [{"name": "p-hold-1-t1-d51-c", "version": "candidate"}, {"name": "p-hold-1-t1-d51-p", "version": "published"}]}}},
             "runs": {"p-d51-0081": {"kind": "baseline", "task": "t1", "session": "0081", "case": "d51", "handed_case": "d51", "package": "p-L0", "valid": True},
                      "p-d53-0081": {"kind": "ordinary", "task": "t1", "session": "0081", "case": "d53", "handed_case": None, "package": "p-L0", "valid": True},
                      "p-d01-0081": {"kind": "trial", "task": "t1", "session": "0081", "case": "d01", "handed_case": "d01", "package": "p-L0", "valid": True},
                      "p-d53-0082": {"kind": "test", "task": "t1", "session": "0081", "case": "d53", "handed_case": "d53", "package": "p-L0", "valid": True},
                      "p-hold-1-t1-d51-c": {"kind": "check", "task": "t1", "session": "0084", "case": "d51", "handed_case": None, "package": "p-c1", "valid": True},
                      "p-hold-1-t1-d51-p": {"kind": "check", "task": "t1", "session": "0081", "case": "d51", "handed_case": None, "package": "p-L0", "valid": True},
                      "p-rc2-t1-d51": {"kind": "recheck", "task": "t1", "session": "0084xab", "case": "d51", "handed_case": None, "package": "p-c2", "valid": True}}}
    assert host.version_name(state, "p-c2") == "L1" and host.version_name(state, "p-c1") is None
    told = {run: host.run_origin(state, run) for run in state["runs"]}
    assert {run: origin["made_for"] for run, origin in told.items()} == {
        "p-d51-0081": "the Actor's development, from the start its first program was written for", "p-d53-0081": "the ordinary start the host drew (no role chose it)",
        "p-d01-0081": "a trial of the Proposer (control)", "p-d53-0082": "the retest of a revision, from the ordinary start the host drew",
        "p-hold-1-t1-d51-c": "the check `hold-1` of the Curator about `steady`", "p-hold-1-t1-d51-p": "the check `hold-1` of the Curator about `steady`",
        "p-rc2-t1-d51": "the recheck of a candidate whose code was revised (the one repair of a round)"}
    assert told["p-d01-0081"]["start"] == "d53" and told["p-d01-0081"]["case"] == "d01"      # a trial that runs from a development start as it is names that start
    copy, original, rechecked = told["p-hold-1-t1-d51-c"], told["p-hold-1-t1-d51-p"], told["p-rc2-t1-d51"]
    assert (copy["program"], copy["program_is"], copy["adapted_to"], copy["copied_from"], copy["library"], copy["library_version"]) == ("0084", "copy", "p-c1", "0081", "p-c1", None)
    assert (original["program"], original["program_is"], original["library_version"]) == ("0081", "program", "L0") and (rechecked["program"], rechecked["program_is"], rechecked["library_version"]) == ("0084", "copy", "L1")
    assert cycle_five.program_words(copy) == "a copy of the program of `t1` that a session adapted to the candidate `p-c1` (session 0084, copied from the program of session 0081)"


def test_a_retest_belongs_to_its_question_and_says_whether_the_question_is_still_open():
    host = Host()
    state: dict[str, Any] = {"passes": 2, "runs": {}, "trials": {}}
    book = host.five_book(state)
    book["questions"] += [{"name": "q1", "session": "0100", "retest_of": None, "open": False, "trials": {"a": "d01"}}, {"name": "q2", "session": "0101", "retest_of": None, "open": True, "trials": {"b": "d02"}, "readings": [{"run": "r"}]}]
    # Both questions of the task are asked and the second is open: it may be tested again once.
    assert [item["name"] for item in host.retestable(state)] == ["q2"] and host.question_name(state, "q2") == "q2-retest" and host.question_name(state, None) == "q3"
    book["questions"][1]["retested"] = "0102"
    book["questions"].append({"name": "q2-retest", "session": "0102", "retest_of": "q2", "open": True, "trials": {"c": "d03"}, "readings": [{"run": "r2"}]})
    # A retest that failed before the behaviour again is open, and is no question that can be tested again; its question has had its retest.
    assert host.retestable(state) == [] and host.question_open(state, book["questions"][1]) is True
    book["questions"][2]["open"] = False      # the Actor's repair was rerun from that scene and reached the behaviour
    assert host.question_open(state, book["questions"][1]) is False and host.question_counts(state)["still_open"] == []
    assert host.question_counts(state)["retest_used_for"] == ["q2"] and host.question_counts(state)["left"] == 0


def test_a_trial_of_the_cycle_is_read_for_a_run_of_its_own_task_only():
    """Framework 0.45.2: the neutral names of trials are the same in every cycle, so the catalog's name beside a run of an earlier task may be the name of a trial of the cycle that runs."""
    host = Host()
    carried = {"session": "0050", "package": "o-L0", "task": "t0", "valid": True, "kind": "history"}
    state = {"part": "0078", "published": "L0", "run_order": ["o-d02-0050", "o-d01-0050", "p-d02-0078"],
             # `d02` of this cycle runs from the development start d53 as it is; `d02` of the earlier task was another scene of another task.
             "trials": {"d02": {"start": "d53", "operations": [], "scene": None}},
             "runs": {"o-d02-0050": {**carried, "cases": "o-0040", "case": "d02", "handed_case": "d02", "handed_as": "d02-0050"},
                      "o-d01-0050": {**carried, "cases": "o-0040-a1", "case": "a-made-scene", "handed_case": "d01", "handed_as": "d01-0050"},
                      "p-d02-0078": {"session": "0078", "package": "p-L0", "task": "t1", "valid": True, "kind": "trial", "cases": "p-0101", "case": "d02", "handed_case": "d02", "handed_as": "d02"}}}
    # The run of the cycle's own task began from the start its trial names.
    assert host.scene_key(state, "p-d02-0078") == ("t1", "start", "d53")
    # 0.45.1 read this cycle's `d02` for the earlier task's run and told it as begun from d53 of another task's scene.
    assert host.scene_key(state, "o-d02-0050") == ("t0", "o-0040", "d02")
    assert host.scene_key(state, "o-d01-0050") == ("t0", "o-0040-a1", "a-made-scene")
