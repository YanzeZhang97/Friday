"""A run from a case of the catalog is planned under the name the host registered the case under (framework 0.45.1).

The first cycle registered with the fifth version of the harness reached the Curator's checks with the real launcher on
2026-12-07. A scene the host makes for a pair is registered, before its look is taken, under the name its session gave
it; the catalog names it as the trial it was run as. A run of a check from such a scene was planned under the catalog's
name, which the host's registry of cases does not hold, and the launcher refused it before any reset. These tests hold
the rule on a stand-in host: the name a run is launched from, the name the Curator is told, the plan of a check, of its
recheck and of the retest of a repaired copy, the step that plans a refused run again, and that nothing changes for a
case that is registered under the catalog's name.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from friday_agent import learning_cycle
from friday_agent.cycle_core import Refused
from friday_agent.cycle_curation import Curation

MADE = {"proposer": "0110", "name": "bowl-on-top", "kind": "case", "task": "t1", "cases": "p-0110-a1", "case": "bowl-on-top", "words": "a copy of a development start in which the host moved a thing",
        "scene": {"file": "x.npy", "sha256": "ab"}, "scene_of_the_trial": True, "start": "d53", "operations": [{"place": "bowl", "relation": "on", "of": "shelf"}]}
NATIVE = {"proposer": "0110", "name": "as-is", "kind": "control", "task": "t1", "cases": "p-0110", "case": "d02", "words": "a development start of the benchmark, as it is",
          "scene": None, "scene_of_the_trial": True, "start": "d53", "operations": []}


class Host(Curation):
    """A stand-in for the host of one cycle: the registration's terms, a state it is given, a record that keeps its lines, and nothing that runs."""

    task, tag = "t1", "p"

    def __init__(self, state: dict[str, Any], *, step: dict[str, Any], host: Path, harness: int = 5, anew: bool = True) -> None:
        self.state, self.step, self.host, self.harness, self.anew = state, step, host, harness, anew
        self.logged: list[dict[str, Any]] = []
        self.saved = 0

    def reg(self) -> dict[str, Any]:
        return {"cycle_harness": self.harness, "matched_runs": "made_anew" if self.anew else None, "plans": {"t1": "l90-1"},
                "cases": {"t1": {"d51": {"cases": "dev", "scene": "a start"}, "d54": {"cases": "dev", "scene": "a start"}}}}

    def load(self) -> dict[str, Any]:
        return self.state

    def save(self, state: Any) -> None:
        self.saved += 1

    def next_step(self, state: Any = None) -> dict[str, Any]:
        return self.step

    def log(self) -> "Host":
        return self

    def add(self, step: str, **told: Any) -> dict[str, Any]:
        self.logged.append({"step": step, **told})
        return told

    def after_runs(self, state: Any) -> None:
        self.logged.append({"step": "after_runs"})

    def arm(self, state: Any, task: str, version: str, *, part: str | None = None) -> dict[str, Any]:
        session = "0118" if version == "candidate" else "0113"
        return {"task": task, "version": version, "session": session, "package": "p-c1" if version == "candidate" else "p-L0", "label": f"p-{task}-{session}", "bundle_hash": "cd" * 32}

    def pilot_item_entry(self, state: Any) -> str:
        return "room"

    @staticmethod
    def pilot_book(state: dict[str, Any]) -> dict[str, Any]:
        return state["pilot"]


def _state(**more: Any) -> dict[str, Any]:
    planned = [{"task": "t1", "case": case, "version": version} for case in ("d01", "d02", "d54") for version in ("candidate", "published")]
    return {"part": "0113", "published": "L0", "trials": {"d01": dict(MADE), "d02": dict(NATIVE)}, "runs": {}, "run_order": [], "to_run": [],
            "curation": {"n": 1, "retain": False, "results": {"room-1": {"route": "evaluator", "skill": "room", "asked_in": "0117", "runs": planned}}}, **more}


def test_a_case_of_the_catalog_is_run_from_the_name_the_host_registered_it_under(tmp_path):
    host = Host(_state(), step={"step": "evaluator_runs", "checks": ["room-1"]}, host=tmp_path)
    state = host.state
    # The catalog names both trials by their neutral names; only the scene the host made is registered under another name.
    assert sorted(host.catalog(state)["t1"]) == ["d01", "d02", "d51", "d54"]
    assert host.registered_case(state, "t1", "d01") == "bowl-on-top"
    assert host.registered_case(state, "t1", "d02") == "d02"
    assert host.registered_case(state, "t1", "d54") == "d54"
    assert host.registered_case(state, "t9", "d01") == "d01"       # a case of another task is no trial of this cycle

    told = host.checks_plan()
    by_name = {run["name"]: run for run in state["to_run"]}
    assert told["to_run"] == ["p-room-1-t1-d01-c", "p-room-1-t1-d01-p", "p-room-1-t1-d02-c", "p-room-1-t1-d02-p", "p-room-1-t1-d54-c", "p-room-1-t1-d54-p"]
    # The names of the runs are the catalog's; the case each is launched from is the registered one, under the label it is registered with.
    for name in ("p-room-1-t1-d01-c", "p-room-1-t1-d01-p"):
        assert (by_name[name]["cases"], by_name[name]["case"], by_name[name]["handed_case"]) == ("p-0110-a1", "bowl-on-top", "d01")
    for name, cases, case in (("p-room-1-t1-d02-c", "p-0110", "d02"), ("p-room-1-t1-d54-p", "dev", "d54")):
        assert (by_name[name]["cases"], by_name[name]["case"]) == (cases, case)
        assert "handed_case" not in by_name[name]      # a case registered under the catalog's name is planned as it always was
    assert {run["kind"] for run in state["to_run"]} == {"check"} and {run["check"] for run in state["to_run"]} == {"room-1"}
    assert by_name["p-room-1-t1-d01-c"]["session"] == "0118" and by_name["p-room-1-t1-d01-p"]["session"] == "0113"


def test_a_run_on_record_from_the_registered_name_answers_a_check_when_runs_are_not_made_anew(tmp_path, monkeypatch):
    state = _state()
    state["runs"] = {"p-d01-0113": {"task": "t1", "session": "0113", "package": "p-L0", "cases": "p-0110-a1", "case": "bowl-on-top", "handed_case": "d01", "kind": "test", "valid": True, "scene": MADE["words"]}}
    state["run_order"] = ["p-d01-0113"]
    state["curation"]["results"]["room-1"]["runs"] = [{"task": "t1", "case": "d01", "version": "published"}]
    host = Host(state, step={"step": "evaluator_runs", "checks": ["room-1"]}, host=tmp_path, anew=False)
    monkeypatch.setattr(Host, "check_run_told", lambda self, state, name, check, *, version: {"name": name, "case": state["runs"][name].get("handed_case") or state["runs"][name]["case"], "version": version})
    told = host.checks_plan()
    # 0.45.0 looked for a run from the catalog's name and found none of the trial's own.
    assert told == {"to_run": [], "reused": ["p-d01-0113"]}
    assert state["curation"]["results"]["room-1"]["runs"] == [{"name": "p-d01-0113", "case": "d01", "version": "published"}]


def test_a_run_of_a_check_that_was_planned_under_a_name_the_registry_does_not_hold_is_planned_again(tmp_path):
    state = _state()
    old = lambda name, session, cases, case: {"name": name, "task": "t1", "session": session, "label": f"p-t1-{session}", "cases": cases, "case": case, "how": "episode", "attempt": 1,  # noqa: E731
                                              "version": "candidate" if session == "0118" else "published", "expected_bundle_hash": "cd" * 32, "kind": "check", "check": "room-1", "chosen_by": "curator:0117"}
    state["to_run"] = [old("p-room-1-t1-d01-c", "0118", "p-0110-a1", "d01"), old("p-room-1-t1-d01-p", "0113", "p-0110-a1", "d01"), old("p-room-1-t1-d02-c", "0118", "p-0110", "d02"), old("p-room-1-t1-d54-p", "0113", "dev", "d54")]
    before = [dict(run) for run in state["to_run"]]
    host = Host(state, step={"step": "runs"}, host=tmp_path)
    told = host.checks_replan()
    assert [item["run"] for item in told["replanned"]] == ["p-room-1-t1-d01-c", "p-room-1-t1-d01-p"]
    assert told["left_as_they_are"] == ["p-room-1-t1-d02-c", "p-room-1-t1-d54-p"]
    for was, now in zip(before, state["to_run"]):
        changed = {key for key in {*was, *now} if was.get(key) != now.get(key)}
        # Nothing but the case a run is launched from, and the catalog's name beside it: the name, the arm, the check and the frozen bundle stay.
        assert changed == ({"case", "handed_case"} if was["case"] == "d01" else set())
    assert (state["to_run"][0]["case"], state["to_run"][0]["handed_case"]) == ("bowl-on-top", "d01")
    assert [line["step"] for line in host.logged] == ["check_runs_replanned"] and host.saved == 1
    assert host.logged[0]["runs"][0] == {"run": "p-room-1-t1-d01-c", "check": "room-1", "cases": "p-0110-a1", "planned_from": "d01", "registered_as": "bowl-on-top"}
    # A second call finds nothing to change and records nothing.
    assert host.checks_replan()["replanned"] == [] and len(host.logged) == 1 and host.saved == 1
    # The record of a cycle takes the line: a step of the cycle is one of the names the record knows.
    assert "check_runs_replanned" in learning_cycle.STEPS
    record = learning_cycle.CycleLog(tmp_path / "cycle.jsonl")
    record.add("check_runs_replanned", chosen_by="host", evidence=[item["run"] for item in told["replanned"]], runs=told["replanned"], what="planned again")
    assert [row["step"] for row in record.entries()] == ["check_runs_replanned"]


def test_a_run_that_is_on_record_is_not_planned_again(tmp_path):
    state = _state()
    state["to_run"] = [{"name": "p-room-1-t1-d01-c", "task": "t1", "session": "0118", "cases": "p-0110-a1", "case": "d01", "kind": "check", "check": "room-1", "attempt": 1, "how": "episode"}]
    (tmp_path / "p-room-1-t1-d01-c").mkdir()
    (tmp_path / "p-room-1-t1-d01-c" / "summary.json").write_text("{}", encoding="utf-8")
    host = Host(state, step={"step": "runs"}, host=tmp_path)
    assert host.checks_replan() == {"replanned": [], "left_as_they_are": ["p-room-1-t1-d01-c"]}
    assert state["to_run"][0]["case"] == "d01" and host.logged == [] and host.saved == 0


def test_the_retest_of_a_repaired_copy_runs_from_the_registered_name_of_the_run_it_retests(tmp_path):
    state = _state(pilot={"repair": {"task": "t1", "kind": "adapter"}})
    state["runs"] = {
        "p-room-1-t1-d01-c": {"task": "t1", "session": "0118", "package": "p-c1", "cases": "p-0110-a1", "case": "bowl-on-top", "handed_case": "d01", "kind": "check", "valid": True},
        "p-room-1-t1-d54-c": {"task": "t1", "session": "0118", "package": "p-c1", "cases": "dev", "case": "d54", "handed_case": None, "kind": "check", "valid": True},
    }
    # What the Curator was told of each run names the case as the catalog does.
    state["curation"]["results"]["room-1"]["runs"] = [{"name": "p-room-1-t1-d01-c", "task": "t1", "case": "d01", "version": "candidate", "valid": True}, {"name": "p-room-1-t1-d54-c", "task": "t1", "case": "d54", "version": "candidate", "valid": True}]
    host = Host(state, step={"step": "retest", "task": "t1"}, host=tmp_path)
    told = host.retest_plan()
    assert told["to_run"] == ["p-rt1-t1-d01", "p-rt1-t1-d54"]
    first, second = state["to_run"]
    assert (first["cases"], first["case"], first["handed_case"], first["of"]) == ("p-0110-a1", "bowl-on-top", "d01", "p-room-1-t1-d01-c")
    assert (second["cases"], second["case"]) == ("dev", "d54") and "handed_case" not in second


def test_nothing_changes_for_a_cycle_whose_trials_are_registered_under_their_neutral_names(tmp_path):
    # A trial of an earlier version of the harness is registered under the neutral name it is run as.
    state = _state()
    state["trials"] = {"d01": {**MADE, "cases": "p-0110", "case": "d01"}, "d02": dict(NATIVE)}
    host = Host(state, step={"step": "evaluator_runs", "checks": ["room-1"]}, host=tmp_path, harness=4)
    host.checks_plan()
    assert all("handed_case" not in run for run in state["to_run"])
    assert [(run["cases"], run["case"]) for run in state["to_run"]] == [("p-0110", "d01"), ("p-0110", "d01"), ("p-0110", "d02"), ("p-0110", "d02"), ("dev", "d54"), ("dev", "d54")]
    assert host.checks_replan()["replanned"] == []


def test_the_plan_of_checks_is_refused_when_the_fixed_rule_does_not_call_for_it(tmp_path):
    host = Host(_state(), step={"step": "runs"}, host=tmp_path)
    with pytest.raises(Refused):
        host.checks_plan()


# ------------------------------------------------------------- framework 0.45.2: a scene the host made in an earlier cycle
OWN = {"proposer": "0143", "name": "bottle-before", "kind": "case", "task": "t2", "cases": "q-0143", "case": "bottle-before", "words": "a scene the host made in the cycle that runs",
       "scene": {"file": "y.npy", "sha256": "cd"}, "scene_of_the_trial": True, "start": "d51", "operations": [{"place": "bottle", "relation": "in_front_of", "of": "bowl"}]}


class Later(Host):
    """The host of a later cycle of the sequence: its task is `t2`; `t1` is the task of an earlier cycle, whose runs it carries and whose trials its catalog lists as cases."""

    task, tag = "t2", "q"

    def reg(self) -> dict[str, Any]:
        return {"cycle_harness": self.harness, "matched_runs": "made_anew" if self.anew else None, "plans": {"t1": "l90-1", "t2": "l90-2"},
                "cases": {"t1": {"d51": {"cases": "dev", "scene": "a start"}, "d54": {"cases": "dev", "scene": "a start"},
                                 "d01": {"cases": "p-0110-a1", "scene": MADE["words"]}, "d02": {"cases": "p-0110", "scene": NATIVE["words"]}},
                          "t2": {"d51": {"cases": "dev2", "scene": "a start of the later task"}}}}


def _carried(session: str, cases: str, case: str, handed: str | None, **more: Any) -> dict[str, Any]:
    return {"task": "t1", "session": session, "package": "p-L0", "cases": cases, "case": case, "handed_case": handed, "kind": "history", "valid": True, "scene": "as it was told", **more}


def _later(**more: Any) -> dict[str, Any]:
    runs = {"p-d01-0113": _carried("0113", "p-0110-a1", "bowl-on-top", "d01"), "p-room-t1-d01-c": _carried("0118", "p-0110-a1", "bowl-on-top", "d01"),
            "p-d02-0113": _carried("0113", "p-0110", "d02", "d02"), "p-d54-0113": _carried("0113", "dev", "d54", None),
            "q-d01-0142": {"task": "t2", "session": "0142", "package": "q-L1", "cases": "q-0143", "case": "bottle-before", "handed_case": "d01", "kind": "trial", "valid": True, "scene": OWN["words"]}}
    # The trials of the cycle that runs bear the same neutral names as the cases of the earlier task: `d01` is another scene here.
    return {"part": "0145", "published": "L1", "trials": {"d01": dict(OWN)}, "runs": runs, "run_order": list(runs), "to_run": [],
            "curation": {"n": 1, "retain": False, "results": {"spots-1": {"route": "evaluator", "skill": "spots", "asked_in": "0146", "runs": [{"task": "t1", "case": case, "version": version} for case in ("d01", "d54") for version in ("candidate", "published")]}}}, **more}


def test_a_scene_made_in_an_earlier_cycle_is_run_from_the_name_it_was_registered_under(tmp_path):
    host = Later(_later(), step={"step": "evaluator_runs", "checks": ["spots-1"]}, host=tmp_path)
    state = host.state
    # The registered name of a case of the earlier task is the name the runs on record from it were launched under.
    assert host.registered_case(state, "t1", "d01") == "bowl-on-top"
    assert host.registered_case(state, "t1", "d02") == "d02" and host.registered_case(state, "t1", "d54") == "d54" and host.registered_case(state, "t1", "d51") == "d51"
    # A trial of the cycle that runs is told as before, though it bears the same neutral name.
    assert host.registered_case(state, "t2", "d01") == "bottle-before"

    told = host.checks_plan()
    by_name = {run["name"]: run for run in state["to_run"]}
    assert told["to_run"] == ["q-spots-1-t1-d01-c", "q-spots-1-t1-d01-p", "q-spots-1-t1-d54-c", "q-spots-1-t1-d54-p"]
    for name in ("q-spots-1-t1-d01-c", "q-spots-1-t1-d01-p"):
        assert (by_name[name]["task"], by_name[name]["cases"], by_name[name]["case"], by_name[name]["handed_case"]) == ("t1", "p-0110-a1", "bowl-on-top", "d01")
    for name in ("q-spots-1-t1-d54-c", "q-spots-1-t1-d54-p"):
        assert (by_name[name]["cases"], by_name[name]["case"]) == ("dev", "d54") and "handed_case" not in by_name[name]


def test_the_catalog_names_are_returned_where_the_runs_on_record_do_not_say_otherwise(tmp_path):
    state = _later()
    host = Later(state, step={"step": "runs"}, host=tmp_path)
    # No run on record from the case: nothing says what it is registered under.
    state["runs"] = {name: info for name, info in state["runs"].items() if info.get("handed_case") != "d01" or info["task"] != "t1"}
    assert host.registered_case(state, "t1", "d01") == "d01"
    # Runs that do not agree, or that are of another label of cases, name nothing.
    state["runs"]["p-x"] = _carried("0113", "p-0110-a1", "bowl-on-top", "d01")
    state["runs"]["p-y"] = _carried("0113", "p-0110-a1", "another-name", "d01")
    assert host.registered_case(state, "t1", "d01") == "d01"
    del state["runs"]["p-y"]
    state["runs"]["p-x"]["cases"] = "another-label"
    assert host.registered_case(state, "t1", "d01") == "d01"
    # A run that was not valid was launched under that name as well.
    state["runs"]["p-x"].update(cases="p-0110-a1", valid=False)
    assert host.registered_case(state, "t1", "d01") == "bowl-on-top"


def test_the_catalog_lists_the_runs_on_record_from_a_scene_made_in_an_earlier_cycle(tmp_path):
    host = Later(_later(), step={"step": "runs"}, host=tmp_path)
    catalog = host.catalog(host.state)
    # 0.45.1 compared the registered name with the catalog's and listed none: a later Curator was told nothing had run from the case.
    assert catalog["t1"]["d01"]["runs"] == ["p-d01-0113", "p-room-t1-d01-c"]
    assert catalog["t1"]["d02"]["runs"] == ["p-d02-0113"] and catalog["t1"]["d54"]["runs"] == ["p-d54-0113"] and catalog["t1"]["d51"]["runs"] == []
    # The trial of the cycle that runs is listed with its own runs, and with none of the earlier task's.
    assert catalog["t2"]["d01"] == {"scene": OWN["words"], "cases": "q-0143", "runs": ["q-d01-0142"]}
    # A run that is not valid is no run of the case, as before.
    host.state["runs"]["p-room-t1-d01-c"]["valid"] = False
    assert host.catalog(host.state)["t1"]["d01"]["runs"] == ["p-d01-0113"]


def test_a_trial_that_names_such_a_case_and_a_refused_run_of_it_are_planned_from_the_registered_name(tmp_path):
    state = _later()
    # What 0.45.1 put on record for a trial the Proposer designed for a check: the catalog's name as the case, and the two runs planned from it.
    state["trials"]["v01"] = {"proposer": "0151", "name": "t1-d01-again", "kind": "case", "for": "check:spots-2", "task": "t1", "cases": "p-0110-a1", "case": "d01", "words": MADE["words"], "scene": None,
                              "scene_of_the_trial": False, "start": None, "operations": []}
    state["curation"]["results"] = {"spots-2": {"route": "proposer", "skill": "spots", "asked_in": "0146", "trials": [state["trials"]["v01"]]}}
    old = lambda name, session: {"name": name, "task": "t1", "session": session, "label": f"q-t1-{session}", "cases": "p-0110-a1", "case": "d01", "how": "episode", "attempt": 1,  # noqa: E731
                                 "version": "candidate" if session == "0150" else "published", "expected_bundle_hash": "cd" * 32, "kind": "check", "check": "spots-2", "chosen_by": "proposer:0151"}
    state["to_run"] = [old("q-spots-2-t1-d01-c", "0150"), old("q-spots-2-t1-d01-p", "0113x")]
    before = [dict(run) for run in state["to_run"]]
    host = Later(state, step={"step": "runs"}, host=tmp_path)
    told = host.checks_replan()
    assert [item["run"] for item in told["replanned"]] == ["q-spots-2-t1-d01-c", "q-spots-2-t1-d01-p"] and told["left_as_they_are"] == []
    for was, now in zip(before, state["to_run"]):
        assert {key for key in {*was, *now} if was.get(key) != now.get(key)} == {"case", "handed_case"}
        assert (now["cases"], now["case"], now["handed_case"]) == ("p-0110-a1", "bowl-on-top", "d01")
    assert [line["step"] for line in host.logged] == ["check_runs_replanned"]
    assert host.checks_replan()["replanned"] == [] and len(host.logged) == 1
    # The plan of the same check by this version gives the same two runs.
    again = Later({**state, "to_run": []}, step={"step": "evaluator_runs", "checks": ["spots-2"]}, host=tmp_path)
    again.checks_plan()
    assert [(run["name"], run["case"], run["handed_case"]) for run in again.state["to_run"]] == [("q-spots-2-t1-d01-c", "bowl-on-top", "d01"), ("q-spots-2-t1-d01-p", "bowl-on-top", "d01")]


def test_a_run_of_another_task_is_told_with_the_words_of_its_own_case(tmp_path):
    host = Later(_later(), step={"step": "runs"}, host=tmp_path)
    state = host.state
    # The catalog's name beside a run of the earlier task is `d01`, and so is a trial of the cycle that runs: the run is told with its own task's words.
    assert host.run_scene(state, "t1", {"cases": "p-0110-a1", "case": "bowl-on-top", "handed_case": "d01"}) == MADE["words"]
    assert host.run_scene(state, "t1", {"cases": "dev", "case": "d54"}) == "a start"
    # A run of the cycle's own task is told as it always was: with its trial's words, or with the words of the registered start.
    assert host.run_scene(state, "t2", {"cases": "q-0143", "case": "bottle-before", "handed_case": "d01"}) == OWN["words"]
    assert host.run_scene(state, "t2", {"cases": "dev2", "case": "d51", "handed_case": "d51"}) == "a start of the later task"
    assert host.run_scene(state, "t2", {"cases": "dev2", "case": "d55"}) == "the registered start d55 of the task (kept on the host)"
