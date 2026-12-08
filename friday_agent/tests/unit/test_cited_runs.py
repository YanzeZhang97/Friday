"""The original side of a matched check may cite a run on record (framework 0.46.0; PROJECT.md D117).

In the first sequence that ran with the fifth version of the cycle's harness both sides of every check were made anew,
as registered, and seven of the Curators' originals repeated a run that was on record. These tests hold the decision
that is now made from records alone where a registration says ``matched_runs: "cited"``: what is compared of the scene,
of the execution, of the scoring and of the evidence; that two names of one start agree and one name in two tasks does
not; that a run of the same program with another version of the library is no match; that runs which do not agree, and
records that are missing or inconsistent, leave the original side to be run; and that the list of cases, the plan of a
run and the lookup of runs on record resolve a case by one resolver.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from friday_agent import cited_runs, cycle_five, cycle_four, cycle_three, learning_cycle, quality_feedback, quality_principles, sequence, skill_round
from friday_agent.cycle_curation import Curation

PLAN = {"suite": "libero_90", "task_id": 41, "task_name": "KITCHEN_put_the_pan", "instruction": "put the pan", "init_mode": "seeded", "seed": 54, "scene_variant": None, "scene_variant_sha256": None,
        "scene_variant_label": None, "perturbation": None, "perturbation_sha256": None, "program": "/h/dev/0113/assembled/program.py", "program_sha256": "p1", "skill_model": "/h/dev/0113/actor_out/skill_model.json",
        "skill_model_sha256": "m1", "monitor_source": None, "monitor_source_sha256": None, "step_budget": 2400, "native_horizon": 600, "settle_steps": 10, "motion_backend": "curobo", "search_ordering": "guided",
        "search_bounds": {"max_depth": 4}, "purpose": "development_revision", "name": "p-d54-0113", "note": "what the actor handed over, from the development case d54 of dev", "expected_bundle_hash": None}
START = {"plan": "l90-41", "seed": 54, "init_mode": None, "scene_sha256": None, "perturbation_sha256": None, "interface_fault_sha256": None}
BUNDLE = "b" * 64
MET = {"completed": True, "1": "met", "2": "met"}


def _candidate(run: str, **more: Any) -> dict[str, Any]:
    plan = {**PLAN, "name": run, **more.pop("plan", {})}
    summary = {"bundle_hash": more.pop("bundle", BUNDLE), "plan": plan, "valid": True, "invalid_reasons": [], "identity": {"framework": {"name": "friday_agent", "version": "0.45.1", "code_hash": "c1"}},
               "shared_calls": {"on": True, "complete": True}, **more.pop("summary", {})}
    return {"run": run, "kind": "test", "valid": True, "summary": summary, "start": dict(START), "group": "development", "scoring": "s1", "evaluation": True, "public": True, "outcome": dict(MET),
            "same_name": False, "order": 0, **more}


def _decide(*candidates: dict[str, Any], **more: Any) -> dict[str, Any]:
    return cited_runs.decide(candidates, **{"planned": {**PLAN, "name": "p-check-t41-d54-p"}, "bundle_hash": BUNDLE, "start": START, "scoring": "s1", "shared_calls": True, **more})


# ----------------------------------------------------------------------------------- what is compared of two plans
def test_two_plans_are_compared_field_by_field_and_a_file_by_the_digest_of_its_content():
    same = {**PLAN, "name": "another", "note": "another note", "expected_bundle_hash": "x", "scene_variant_label": "d02",
            "program": "/h/dev/0113xab/assembled/program.py", "skill_model": "/h/dev/0113xab/actor_out/skill_model.json"}
    # The name of a run, its note, the name a case was registered under and the place of a file are no part of what ran.
    assert cited_runs.plan_differences(PLAN, same) == {"scene": [], "settings": []}
    assert cited_runs.plan_differences(PLAN, {**PLAN, "seed": 53}) == {"scene": ["seed"], "settings": []}
    assert cited_runs.plan_differences(PLAN, {**PLAN, "task_id": 25, "task_name": "KITCHEN_put_the_bowl", "instruction": "put the bowl"})["scene"] == ["instruction", "task_id", "task_name"]
    assert cited_runs.plan_differences(PLAN, {**PLAN, "init_mode": "saved", "scene_variant": "/h/scenes/a.npy", "scene_variant_sha256": "f1"})["scene"] == ["init_mode", "scene_variant", "scene_variant_sha256"]
    assert cited_runs.plan_differences(PLAN, {**PLAN, "step_budget": 1200, "motion_backend": None}) == {"scene": [], "settings": ["motion_backend", "step_budget"]}
    # The same program with another version of the library is another assembled program: its digest differs.
    assert cited_runs.plan_differences(PLAN, {**PLAN, "program_sha256": "p2"}) == {"scene": [], "settings": ["program_sha256"]}
    # A field one plan holds and the other does not is a difference; so is a file that is named with no digest.
    assert cited_runs.plan_differences(PLAN, {**PLAN, "motion_execution": "one_waypoint_a_step"})["settings"] == ["motion_execution"]
    assert cited_runs.plan_differences({**PLAN, "scene_variant": "/h/scenes/a.npy"}, {**PLAN, "scene_variant": "/h/scenes/a.npy"})["scene"] == ["scene_variant"]
    made = {**PLAN, "init_mode": "saved", "scene_variant": "/h/scenes/a.npy", "scene_variant_sha256": "f1", "scene_variant_label": "bowl-on-top"}
    assert cited_runs.plan_differences(made, {**made, "scene_variant": "/elsewhere/a.npy", "scene_variant_label": "d01"}) == {"scene": [], "settings": []}
    assert cited_runs.plan_differences(made, {**made, "scene_variant_sha256": "f2"})["scene"] == ["scene_variant_sha256"]


def test_the_scoring_of_a_registration_is_read_for_the_task_of_the_run():
    first = {"scoring": {"evaluator": "v8", "evaluation_file": "handling.v8.json", "reference": {"sha256": "r"}, "moved_thing": {"t41": "pan"}, "placed": {"t41": ["pan"]}}, "score_script": "score39.sh",
             "quality_principles": {"version": 2, "sha256": "q", "wording": "w"}, "quality_feedback": {"answers": "by rule"}}
    later = {**first, "scoring": {**first["scoring"], "moved_thing": {"t41": "pan", "t25": "bowl"}, "placed": {"t41": ["pan"], "t25": ["bowl"]}}}
    # A later cycle of a sequence registers more tasks: for one task its rules are what they were.
    assert cited_runs.scoring_rules(first, "t41") == cited_runs.scoring_rules(later, "t41")
    assert cited_runs.scoring_rules(later, "t41") != cited_runs.scoring_rules(later, "t25")
    for changed in ({**first, "score_script": "other.sh"}, {**first, "scoring": {**first["scoring"], "evaluation_file": "handling.v9.json"}}, {**first, "quality_principles": {"version": 3, "sha256": "x"}}):
        assert cited_runs.canonical(cited_runs.scoring_rules(changed, "t41")) != cited_runs.canonical(cited_runs.scoring_rules(first, "t41"))


# ----------------------------------------------------------------------------------- the decision
def test_a_run_of_the_same_bundle_from_the_same_start_under_the_same_settings_is_cited():
    told = _decide(_candidate("p-d54-0113", order=3), _candidate("p-d51-0113", plan={"seed": 51}, start={**START, "seed": 51}), _candidate("p-d54-0109", bundle="a" * 64))
    assert told["cite"] == "p-d54-0113" and told["agreeing"] == [] and told["rule"] == cited_runs.RULE
    assert told["executed_under"] == {"name": "friday_agent", "version": "0.45.1", "code_hash": "c1"}
    # A run of another bundle is no candidate; a run of the same bundle from another start is told as that.
    assert [(item["run"], item["verdict"]) for item in told["considered"]] == [("p-d54-0113", "match"), ("p-d51-0113", "another_scene")]
    assert told["considered"][1]["differs_in"] == ["seed"] and told["runs_read"] == 3


def test_two_names_of_one_start_agree_and_the_run_under_the_name_the_check_names_is_taken_first():
    under_another_name = _candidate("p-d02-0131", order=5, plan={"note": "from the development case d02 of p-0128"})
    under_this_name = _candidate("p-d54-0131", order=2, same_name=True)
    told = _decide(under_another_name, under_this_name)
    assert told["cite"] == "p-d54-0131" and told["agreeing"] == ["p-d02-0131"] and told["cited_under_the_name_the_check_names"] is True
    # With no run under the name the check names, the run under the other name is cited: the start is the same.
    told = _decide(under_another_name)
    assert told["cite"] == "p-d02-0131" and told["cited_under_the_name_the_check_names"] is False
    # Of several, the newest.
    assert _decide(_candidate("a", order=1), _candidate("b", order=7), _candidate("c", order=4))["cite"] == "b"


def test_one_name_in_two_tasks_and_a_later_library_are_no_match():
    bottle = _candidate("p3-d01-0142", plan={"task_id": 25, "task_name": "KITCHEN_put_the_bowl", "instruction": "put the bowl", "seed": 51, "init_mode": "saved", "scene_variant": "/h/s/b.npy", "scene_variant_sha256": "fb"},
                        start={**START, "plan": "l90-25", "seed": 51, "init_mode": "saved", "scene_sha256": "fb"})
    assert _decide(bottle)["cite"] is None and "none of them began from this registered start" in _decide(bottle)["why"]
    # The program of an earlier task with the library of a later version is another bundle, whatever its text and its scene.
    later_library = _candidate("p3-check-t41-d54-p", bundle="c" * 64, plan={"program_sha256": "p2"})
    told = _decide(later_library)
    assert told["cite"] is None and told["why"] == "no run of this frozen program and library is on record" and told["considered"] == []


@pytest.mark.parametrize(
    ("more", "verdict", "words"),
    [
        ({"plan": {"step_budget": 1200}}, "other_settings", "it ran under other settings (step_budget)"),
        ({"start": None}, "record_missing", "does not resolve the case the run is kept under"),
        ({"start": {**START, "seed": 53}}, "record_inconsistent", "the records do not agree"),
        ({"valid": False}, "not_a_development_run", "the run is not valid"),
        ({"summary": {"invalid_reasons": ["a host failure"]}}, "not_a_development_run", "the run is not valid"),
        ({"kind": "publication"}, "not_a_development_run", "no development run from a case registered for development"),
        ({"group": "validation"}, "not_a_development_run", "no development run from a case registered for development"),
        ({"scoring": None}, "record_missing", "the registration it was scored under is not on record"),
        ({"scoring": "s2"}, "other_scoring", "scored under other registered rules"),
        ({"evaluation": False}, "evidence_missing", "the host does not hold its evaluation"),
        ({"public": False}, "evidence_missing", "the host does not hold its public record"),
        ({"summary": {"shared_calls": {"on": True, "complete": False}}}, "evidence_missing", "a complete record of its calls into the library"),
        ({"summary": {"shared_calls": {"on": False}}}, "evidence_missing", "a complete record of its calls into the library"),
    ],
)
def test_a_record_that_is_missing_or_does_not_agree_on_a_condition_that_matters_is_not_cited(more, verdict, words):
    told = _decide(_candidate("p-d54-0113", **more))
    assert told["cite"] is None and told["considered"][0]["verdict"] == verdict
    assert told["why"].startswith("no run on record can be cited: `p-d54-0113`: ") and words in told["why"]


def test_a_run_whose_summary_is_not_on_record_is_not_read_and_matching_runs_that_do_not_agree_are_not_cited():
    told = _decide({**_candidate("p-d54-0113"), "summary": None})
    assert told["cite"] is None and told["runs_with_no_summary"] == ["p-d54-0113"] and told["considered"] == [] and told["why"] == "no run of this frozen program and library is on record"
    # A cycle without the host's record of calls asks for none.
    assert _decide(_candidate("p-d54-0113", summary={"shared_calls": {"on": False}}), shared_calls=False)["cite"] == "p-d54-0113"
    failed = _candidate("p-d54-0113-again", order=4, outcome={"completed": False, "1": "met", "2": "violated"})
    told = _decide(_candidate("p-d54-0113", order=2), failed)
    assert told["cite"] is None and "do not agree on the outcome" in told["why"] and "`p-d54-0113`" in told["why"] and "`p-d54-0113-again`" in told["why"]
    assert _decide(_candidate("p-d54-0113", outcome=None))["cite"] is None       # an outcome that is not on record cannot be agreed with
    # Runs that failed alike agree: what is cited is the run the check would make, whatever it showed.
    assert _decide(failed, {**failed, "run": "p-d02-0113", "order": 1})["cite"] == "p-d54-0113-again"


def test_what_the_curator_is_told_of_a_cited_run_and_of_the_two_runs_of_a_check():
    line = cited_runs.told_line({"name": "p-d54-0113", "task": "t41", "cited": {"bundle_hash": BUNDLE, "agreeing": ["p-d02-0113"], "made_as": "`p-d54-0113` (the program of `t41` (session 0113), with the library at L0, from `d54`; made as the retest of a revision)"}})
    assert line.startswith("- `p-d54-0113` is a run on record, cited for the side of the program as it is: it was not made for this check and was not made again.")
    assert "made as the retest of a revision" in line and "counted once, where it was made" in line and "1 other run(s) on record match as well" in line
    assert "its record is with the records of its task (`tasks/t41/records/`)" in line
    tasks = {"t12": {"language": "<i>", "earlier": {}, "records": {"r1": None}, "preferences": []}}
    limits = {"runs": 12, "proposer_requests": 1, "sessions_after_this": 2, "adaptations": 2}
    text = learning_cycle.curator_text(version="L0", package_files=("README.md",), tasks=tasks, history=(), allowance_tokens=1, quality=quality_principles.block((), 2), second=True,
                                       asking=quality_feedback.by_rule_text(), trigger=cycle_four.CURATOR_TRIGGER, limits=limits)
    plain = cycle_five.curator_text(cycle_four.curator_text(cycle_three.curator_text(text, comparing=False), {"candidates": 3, "earlier": False, "second": None, "repair_left": True}), {"request_left": True})
    told = cited_runs.curator_text(plain)
    assert "the program as it is and its adapted copy are run" in plain and "the program as it is and its adapted copy are run" not in told
    assert "The host then cites that run by its ID and does not make it again" in told and "made for the check or cited from the record" in told
    back = told
    for old, new, _what in cited_runs.CURATOR_SWAPS:
        back = back.replace(new, old)
    assert back == plain
    with pytest.raises(ValueError, match="cites runs"):
        cited_runs.curator_text(told)
    results = [{"id": "room-1", "skill": "room", "route": "evaluator", "status": "run", "runs": [
        {"name": "p-d54-0113", "task": "t41", "case": "d54", "scene": "a start", "version": "published", "completed": True, "contradicted": False, "skill": {}, "cited": {"bundle_hash": BUNDLE, "agreeing": [], "made_as": "x"}},
        {"name": "p-room-1-t41-d54-c", "task": "t41", "case": "d54", "scene": "a start", "version": "candidate", "completed": True, "contradicted": False, "skill": {}}]}]
    index = learning_cycle.verification_text(results)
    assert index.count("is a run on record, cited for the side of the program as it is") == 1
    without = [{**results[0], "runs": [{key: value for key, value in run.items() if key != "cited"} for run in results[0]["runs"]]}]
    assert "cited" not in learning_cycle.verification_text(without)


# ----------------------------------------------------------------------------------- one resolver, on a stand-in host
MADE = {"proposer": "0110", "name": "bowl-on-top", "kind": "case", "task": "t1", "cases": "p-0110-a1", "case": "bowl-on-top", "words": "a copy of a development start in which the host moved a thing",
        "scene_of_the_trial": True, "start": "d53", "operations": [{"place": "bowl", "relation": "on", "of": "shelf"}]}
NATIVE = {"proposer": "0110", "name": "as-is", "kind": "control", "task": "t1", "cases": "p-0110", "case": "d02", "words": "a development start of the benchmark, as it is", "scene": None,
          "scene_of_the_trial": True, "start": "d53", "operations": []}


class Host(Curation):
    """A stand-in for the host of one cycle: a registration, a state, the host's real registry of cases, summaries on disk, and a launcher that plans from that registry and launches nothing."""

    task, tag = "t1", "p"

    def __init__(self, state: dict[str, Any], *, root: Path, matched: str | None = "cited", cases: dict[str, Any] | None = None) -> None:
        self.state, self.host, self.public, self.matched = state, root / "host_only", root / "public", matched
        self.cases = cases or {"t1": {"d53": {"cases": "dev", "scene": "a start"}, "d54": {"cases": "dev", "scene": "a start"}}}
        self.logged: list[dict[str, Any]] = []
        self.planned_from: list[tuple[str, str, str]] = []

    def reg(self) -> dict[str, Any]:
        return {"cycle_harness": 5, "matched_runs": self.matched, "plans": {"t1": "l90-1", "t0": "l90-0"}, "cases": self.cases, "scoring": {"evaluation_file": "handling.v8.json", "moved_thing": {}, "placed": {}},
                "host": {"sha256": "h" * 64}}

    def load(self) -> dict[str, Any]:
        return self.state

    def save(self, state: Any) -> None:
        pass

    def next_step(self, state: Any = None) -> dict[str, Any]:
        return {"step": "evaluator_runs", "checks": ["room-1"]}

    def log(self) -> "Host":
        return self

    def add(self, step: str, **told: Any) -> dict[str, Any]:
        assert step in learning_cycle.STEPS
        self.logged.append({"step": step, **told})
        return told

    def after_runs(self, state: Any) -> None:
        self.logged.append({"step": "after_runs"})

    def arm(self, state: Any, task: str, version: str, *, part: str | None = None) -> dict[str, Any]:
        session = "0118" if version == "candidate" else "0113"
        return {"task": task, "version": version, "session": session, "package": "p-c1" if version == "candidate" else "p-L0", "label": f"p-{task}-{session}", "bundle_hash": ("c" if version == "candidate" else "b") * 64}

    def earlier_cycles(self) -> list[dict[str, Any]]:
        return []

    def completed(self, run: str) -> bool:
        return True

    def run_origin(self, state: Any, run: str) -> dict[str, Any]:
        info = state["runs"][run]
        return {"run": run, "cycle": "p", "task": info["task"], "start": info["case"], "case": info.get("handed_case") or info["case"], "kind": info["kind"], "made_for": "the retest of a revision", "program": info["session"],
                "program_is": "program", "library": info["package"], "library_version": "L0", "valid": True}

    def check_run_told(self, state: Any, name: str, check: str, *, version: str) -> dict[str, Any]:
        return {"name": name, "task": state["runs"][name]["task"], "case": state["runs"][name].get("handed_case") or state["runs"][name]["case"], "version": version, "valid": True, "completed": True}

    def plan_of(self, session: str, task: str, cases: str, case: str, name: str) -> dict[str, Any]:
        """What the stand-in launcher plans: the start the registry gives the case, and the settings of the task."""
        start = skill_round.case_start(self.host, cases, case, groups=("development",))["start"]
        return {**PLAN, "task_id": 1, "init_mode": "seeded", "name": name, "program": f"/h/dev/{session}/assembled/program.py", "program_sha256": f"program-of-{session}",
                **{key: (str(value) if isinstance(value, Path) else value) for key, value in start.items()}}

    def planned_inputs(self, arm: Any, *, task: str, cases: str, case: str, name: str) -> dict[str, Any] | None:
        self.planned_from.append((arm["session"], cases, case))
        try:
            return self.plan_of(arm["session"], task, cases, case, name)
        except ValueError:
            return None

    def ran(self, run: str, *, session: str, cases: str, case: str, handed_case: str | None = None, kind: str = "test", bundle: str = "b" * 64, task: str = "t1", package: str = "p-L0", **more: Any) -> None:
        """Put one run on record as the host keeps it: its line in the state, its summary, its evaluation and its public record."""
        self.state["runs"][run] = {"task": task, "session": session, "package": package, "cases": cases, "case": case, "handed_case": handed_case, "kind": kind, "valid": True, "scene": "a start", "attempt": 1, "slot": None}
        self.state.setdefault("run_order", []).append(run)
        self.state.setdefault("quality", {"answers": {}})["answers"][run] = {"1": "met", "2": "met"}
        (self.host / run).mkdir(parents=True)
        (self.public / run).mkdir(parents=True)
        summary = {"bundle_hash": bundle, "plan": {**self.plan_of(session, task, cases, case, run), **more.pop("plan", {})}, "valid": True, "invalid_reasons": [],
                   "identity": {"framework": {"name": "friday_agent", "version": "0.45.1", "code_hash": "c1"}}, "shared_calls": {"on": True, "complete": True}}
        (self.host / run / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
        for name in ("evaluation.json", "handling.v8.json"):
            (self.host / run / name).write_text("{}", encoding="utf-8")


def _host(tmp_path: Path, **more: Any) -> Host:
    planned = [{"task": "t1", "case": case, "version": version} for case in ("d01", "d02", "d54") for version in ("candidate", "published")]
    state = {"part": "0113", "published": "L0", "trials": {"d01": dict(MADE), "d02": dict(NATIVE)}, "runs": {}, "run_order": [], "to_run": [],
             "curation": {"n": 1, "retain": False, "results": {"room-1": {"route": "evaluator", "skill": "room", "asked_in": "0117", "runs": planned}}}}
    tmp_path.mkdir(parents=True, exist_ok=True)
    host = Host(state, root=tmp_path, **more)
    scene = tmp_path / "bowl.npy"
    scene.write_bytes(b"a saved start in which the bowl is on top")
    by = {"by": "a test", "note": "the cases of a stand-in host"}
    native = {"variation": "the suite's own scene", "intent": "a start as it is", "scene": None}
    skill_round.register_cases(host.host, "dev", situations={"native": native}, cases={name: {"situation": "native", "seed": seed, "group": "development"} for name, seed in (("d53", 53), ("d54", 54))}, **by)
    skill_round.register_cases(host.host, "p-0110", situations={"d02": native}, cases={"d02": {"situation": "d02", "seed": 53, "group": "development"}}, **by)
    skill_round.register_cases(host.host, "p-0110-a1", situations={"bowl-on-top": {"variation": "the bowl is on top", "intent": "a blocked top", "scene": str(scene)}},
                               cases={"bowl-on-top": {"situation": "bowl-on-top", "seed": 53, "group": "development"}}, **by)
    return host


def test_the_three_paths_resolve_a_case_to_one_registered_start(tmp_path):
    host = _host(tmp_path)
    state = host.state
    made, control, native = host.registered_start(state, "t1", "d01"), host.registered_start(state, "t1", "d02"), host.registered_start(state, "t1", "d53")
    # The scene the host made is registered under the name its session gave it; the control of the pair is the development start it runs as it is.
    assert (made["cases"], made["case"], made["identity"]["init_mode"], made["identity"]["seed"]) == ("p-0110-a1", "bowl-on-top", "saved", 53) and len(made["identity"]["scene_sha256"]) == 64
    assert control["identity"] == native["identity"] == {"plan": "l90-1", "seed": 53, "init_mode": None, "scene_sha256": None, "perturbation_sha256": None, "interface_fault_sha256": None}
    assert (control["cases"], control["case"]) == ("p-0110", "d02") and (native["cases"], native["case"]) == ("dev", "d53") and made["identity"] != native["identity"]
    assert host.registered_start(state, "t1", "d54")["identity"]["seed"] == 54 and host.registered_start(state, "t1", "d99") is None and host.start_of("t1", "dev", "d99") is None
    # The launcher plans from the same name and the same registry: what it would run is the start the list of cases tells.
    assert host.plan_of("0113", "t1", made["cases"], made["case"], "x")["scene_variant_sha256"] == made["identity"]["scene_sha256"]

    host.ran("p-d01-0113", session="0113", cases="p-0110-a1", case="bowl-on-top", handed_case="d01")
    host.ran("p-d02-0113", session="0113", cases="p-0110", case="d02", handed_case="d02")
    host.ran("p-d54-0113", session="0113", cases="dev", case="d54")
    listed = host.catalog(state)["t1"]
    # The runs of a case are the runs from its registered start, under whatever name each was launched: the control and the start behind it list the same run.
    assert listed["d01"]["runs"] == ["p-d01-0113"] and listed["d02"]["runs"] == listed["d53"]["runs"] == ["p-d02-0113"] and listed["d54"]["runs"] == ["p-d54-0113"]
    # A cycle whose registration does not cite lists a run under the name it was launched under, as before.
    plain = Host(state, root=tmp_path, matched="made_anew").catalog(state)["t1"]
    assert plain["d02"]["runs"] == ["p-d02-0113"] and plain["d53"]["runs"] == [] and plain["d01"]["runs"] == ["p-d01-0113"]


def test_the_original_side_of_a_check_cites_a_run_on_record_and_the_copy_is_run(tmp_path):
    host = _host(tmp_path)
    state = host.state
    host.ran("p-d01-0113", session="0113", cases="p-0110-a1", case="bowl-on-top", handed_case="d01")
    host.ran("p-d01-0112", session="0112", cases="p-0110-a1", case="bowl-on-top", handed_case="d01", bundle="a" * 64)      # an earlier version of the program: another bundle
    host.ran("p-d02-0113", session="0113", cases="p-0110", case="d02", handed_case="d02")                                  # the control: the development start d53 as it is
    told = host.checks_plan()
    # d01: the run of the frozen program from the scene is cited. d02: likewise. d54: no run of the frozen program from it is on record, so both sides are run.
    assert told["reused"] == ["p-d01-0113", "p-d02-0113"]
    assert told["to_run"] == ["p-room-1-t1-d01-c", "p-room-1-t1-d02-c", "p-room-1-t1-d54-c", "p-room-1-t1-d54-p"]
    assert {run["session"] for run in state["to_run"] if run["name"].endswith("-c")} == {"0118"}
    by_name = {run["name"]: run for run in state["to_run"]}
    assert (by_name["p-room-1-t1-d01-c"]["cases"], by_name["p-room-1-t1-d01-c"]["case"], by_name["p-room-1-t1-d01-c"]["handed_case"]) == ("p-0110-a1", "bowl-on-top", "d01")
    # The launcher was asked for the plan of each original side under the registered name, and launched nothing.
    assert host.planned_from == [("0113", "p-0110-a1", "bowl-on-top"), ("0113", "p-0110", "d02"), ("0113", "dev", "d54")]
    rows = {run["name"]: run for run in state["curation"]["results"]["room-1"]["runs"]}
    cited = rows["p-d01-0113"]["cited"]
    assert rows["p-d01-0113"]["version"] == "published" and rows["p-d01-0113"]["case"] == "d01"
    assert cited["run"] == "p-d01-0113" and cited["for_the_check"] == "room-1" and cited["rule"] == cited_runs.RULE and cited["agreeing"] == []
    # The run keeps the label and the provenance it was made with; both the host that cites and the framework that executed are kept.
    assert cited["origin"]["kind"] == "test" and cited["origin"]["made_for"] == "the retest of a revision" and "made as the retest of a revision" in cited["made_as"]
    assert cited["executed_under"]["version"] == "0.45.1" and set(cited["cited_by_the_host"]) == {"framework_version", "host_sha256"} and cited["counted"].startswith("once")
    assert cited["registered_start"]["case"] == "bowl-on-top" and cited["registered_start"]["init_mode"] == "saved"
    decided = [line for line in host.logged if line["step"] == "original_side_decided"]
    assert [(line["case"], line["cited"]) for line in decided] == [("d01", "p-d01-0113"), ("d02", "p-d02-0113"), ("d54", None)]
    assert decided[2]["why"] == "runs of this frozen program and library are on record, and none of them began from this registered start"
    assert [item["verdict"] for item in decided[0]["considered"]] == ["match", "another_scene"]
    reused = [line for line in host.logged if line["step"] == "check_run"]
    assert [(line["run"], line["reused"], line["cited"]["run"]) for line in reused] == [("p-d01-0113", True, "p-d01-0113"), ("p-d02-0113", True, "p-d02-0113")]
    # No run was added to the record of the cycle for a citation: an episode is counted once.
    assert sorted(state["runs"]) == ["p-d01-0112", "p-d01-0113", "p-d02-0113"]


def test_a_start_run_under_another_name_is_cited_and_runs_that_do_not_agree_are_not(tmp_path):
    host = _host(tmp_path)
    state = host.state
    state["curation"]["results"]["room-1"]["runs"] = [{"task": "t1", "case": "d53", "version": "published"}]
    host.ran("p-d02-0113", session="0113", cases="p-0110", case="d02", handed_case="d02")       # made under the name of the pair's control
    told = host.checks_plan()
    assert told == {"to_run": [], "reused": ["p-d02-0113"]}
    cited = state["curation"]["results"]["room-1"]["runs"][0]["cited"]
    assert cited["registered_start"]["case"] == "d53" and cited["origin"]["start"] == "d02"

    again = _host(tmp_path / "again")
    again.state["curation"]["results"]["room-1"]["runs"] = [{"task": "t1", "case": "d53", "version": "published"}]
    again.ran("p-d02-0113", session="0113", cases="p-0110", case="d02", handed_case="d02")
    again.ran("p-d53-0113", session="0113", cases="dev", case="d53")
    again.completed = lambda run: run != "p-d53-0113"        # the two runs of the same bundle from the same start ended differently
    told = again.checks_plan()
    assert told == {"to_run": ["p-room-1-t1-d53-p"], "reused": []}
    assert "do not agree on the outcome" in [line for line in again.logged if line["step"] == "original_side_decided"][0]["why"]


def test_a_registration_that_does_not_cite_plans_both_sides_as_before(tmp_path):
    for matched in ("made_anew", None):
        host = _host(tmp_path / str(matched), matched=matched)
        host.ran("p-d01-0113", session="0113", cases="p-0110-a1", case="bowl-on-top", handed_case="d01")
        told = host.checks_plan()
        assert not [line for line in host.logged if line["step"] == "original_side_decided"] and host.planned_from == []
        if matched == "made_anew":
            assert told["reused"] == [] and len(told["to_run"]) == 6
        else:       # without the term a valid run of that side from that case answers, by its names, as it always did
            assert told["reused"] == ["p-d01-0113"] and "cited" not in host.state["curation"]["results"]["room-1"]["runs"][0]


def test_a_scene_of_an_earlier_task_is_resolved_from_the_registration_then_the_runs_then_the_registry(tmp_path):
    cases = {"t0": {"d01": {"cases": "p-0110-a1", "scene": "a scene the host made", "registered_as": "bowl-on-top"}}, "t1": {"d54": {"cases": "dev", "scene": "a start"}}}
    host = _host(tmp_path, cases=cases)
    host.state["trials"] = {"d01": {**MADE, "case": "d01", "cases": "p-0143"}}       # a trial of this cycle bears the same neutral name
    # A registration this version writes keeps the registered name.
    assert host.registered_case(host.state, "t0", "d01") == "bowl-on-top" and host.registered_case(host.state, "t1", "d01") == "d01"
    # A registration of an earlier version does not; with no run of that task on record the host's registry answers: the label holds one case.
    host.cases = {"t0": {"d01": {"cases": "p-0110-a1", "scene": "a scene the host made"}}, "t1": cases["t1"]}
    assert host.registered_case(host.state, "t0", "d01") == "bowl-on-top"
    assert host.registered_names("p-0110-a1") == ["bowl-on-top"] and host.registered_names("dev") == ["d53", "d54"] and host.registered_names("none") == []
    # A label that holds the name itself, or several cases, changes nothing.
    host.cases = {"t0": {"d54": {"cases": "dev", "scene": "a start"}, "d09": {"cases": "dev", "scene": "a start"}}}
    assert host.registered_case(host.state, "t0", "d54") == "d54" and host.registered_case(host.state, "t0", "d09") == "d09"
    # The scene of the other task and the trial of this one are different starts under one name.
    host.cases = cases
    assert host.registered_start(host.state, "t0", "d01")["identity"]["plan"] == "l90-0" and host.registered_start(host.state, "t0", "d01")["case"] == "bowl-on-top"


def test_the_registration_of_a_later_cycle_keeps_the_name_a_scene_of_an_earlier_task_was_registered_under():
    sheet = {"cases_label": "dev", "starts": {"d53": {"seed": 53}, "d54": {"seed": 54}}}
    state = {"trials": {"d01": dict(MADE), "d02": dict(NATIVE), "v01": {"case": "d01", "cases": "p-0110-a1", "task": "t0", "scene_of_the_trial": False, "words": "a case of the catalog"}}}
    listed = sequence.cases_of_an_earlier_task(sheet, state)
    assert sorted(listed) == ["d01", "d02", "d53", "d54"]      # a trial that names a case of the catalog is no scene of its own
    assert listed["d53"] == {"cases": "dev", "scene": "a development start of the benchmark, as it is"}
    # The scene the host made keeps both names: the neutral one a role reads and the one the launcher needs.
    assert listed["d01"] == {"cases": "p-0110-a1", "scene": MADE["words"], "registered_as": "bowl-on-top"}
    assert listed["d02"] == {"cases": "p-0110", "scene": NATIVE["words"], "registered_as": "d02"}
