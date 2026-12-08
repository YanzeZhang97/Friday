"""The skill model: the check of a hand-over, the composed program, and one episode of it in the program worker."""

from __future__ import annotations

import copy
import json

import pytest

from friday_agent import skill_model
from friday_agent.api import public_tool_specs
from friday_agent.broker import ProcessLimits
from friday_agent.isolation.planner import Bounds
from friday_agent.run import PLANNER_EVENT, run_episode
from support import Rig

# The example of the guide: the arm of the stand-in environment, a first joint that is "raised" and a
# joint that "presses". Pressing counts only while the arm is raised. Nothing of a real task.
PROGRAM = skill_model.EXAMPLE_PROGRAM
model = skill_model.example_model


def tools(tmp_path) -> tuple[str, ...]:
    return tuple(spec.name for spec in public_tool_specs(Rig(tmp_path).adapter))


def text_of(mapping: dict) -> str:
    return json.dumps(mapping, indent=1)


# ------------------------------------------------------------------------- the check
def test_a_model_that_can_run_is_not_refused(tmp_path):
    assert skill_model.check(text_of(model()), PROGRAM, tools(tmp_path)) == []
    assert skill_model.notes(text_of(model()), PROGRAM) == []


@pytest.mark.parametrize(
    "change, words",
    [
        (lambda m: m.update(schema=2), "schema"),
        (lambda m: m.update(extra=1), "unknown entry extra"),
        (lambda m: m.update(observe="look"), "defines no function `look`"),
        (lambda m: m.update(observe="goal_reached"), "it is called as `observe(previous, focus)`"),
        (lambda m: m["goal"].update(check=None), "goal.check"),
        (lambda m: m["skills"][0].update(name="Press"), "lower-case name"),
        (lambda m: m["skills"][1].update(name="press"), "two skills have this name"),
        (lambda m: m["skills"][0]["conditions"][0].update(kind="hard"), "kind: one of required, advisory"),
        (lambda m: m["skills"][0]["conditions"][0].update(basis="guess"), "basis: one of"),
        (lambda m: m["skills"][0]["conditions"][0].update(observe=["height"]), "a list of facts of `facts`"),
        (lambda m: m["skills"][0]["conditions"][0].pop("scope"), "scope: a text"),
        (lambda m: m["skills"][0]["conditions"][0].update(support="many"), "support: a list"),
        (lambda m: m["skills"][0]["effects"][0].update(needed_by=["raise_arm.ready"]), "neither `goal` nor a condition"),
        (lambda m: m["skills"][0]["conditions"][0].pop("claim"), "claim: a text"),
        (lambda m: m["skills"][0].update(roles=["joint"]), "roles: an object"),
        (lambda m: m["skills"][1]["effects"][0].update(tolerance=-1), "tolerance"),
        (lambda m: m["skills"][0].update(cost_steps="few"), "cost_steps"),
        (lambda m: m["skills"][0]["checks"].update(completion="raised"), "it is called as `completion(before, after, binding)`"),
        (lambda m: m["skills"][1]["checks"]["progress"][0].update(on_cancel={"reason": "stalled", "then": "retry"}), "on_cancel"),
        (lambda m: m.update(skills=[]), "skills: a list of at least one skill"),
    ],
)
def test_what_cannot_run_is_refused_with_words_about_the_hand_over(tmp_path, change, words):
    changed = model()
    change(changed)
    found = skill_model.check(text_of(changed), PROGRAM, tools(tmp_path))
    assert any(words in line for line in found), found


def test_the_source_is_checked_like_any_program(tmp_path):
    names = tools(tmp_path)
    assert any("not JSON" in line for line in skill_model.check("{", PROGRAM, names))
    assert any("reads names that nothing gives it: hasattr" in line for line in skill_model.check(text_of(model()), PROGRAM + "\nhasattr(1, 'real')\n", names))
    assert not any("reads names" in line for line in skill_model.check(text_of(model()), PROGRAM + "\nisinstance(1, int)\n", names))       # framework 0.46.0: `isinstance` is given
    assert any("planner's entry" in line for line in skill_model.check(text_of(model()), PROGRAM + "\ndef run_skill_model(a, b):\n    return 1\n", names))
    assert any("program rejected" in line for line in skill_model.check(text_of(model()), "class A:\n    pass\n", names))
    found = skill_model.check(text_of(model()), PROGRAM + "\nSTART = joints()\nNOW = get_robot_state()\nMETA = libero.get_task_metadata()\n", names)
    loaded = [line for line in found if "while the source is loaded" in line]
    assert len(loaded) == 3
    assert "`joints` is called while the source is loaded and calls the tool `get_robot_state`" in loaded[0]
    assert "`get_robot_state`" in loaded[1] and "`libero.get_task_metadata`" in loaded[2]
    # A whole program left at the end of the file: found through the functions it calls.
    script = PROGRAM + "\n\ndef run():\n    return press_execute(None, {})\n\n\nresult = run()\n"
    (line,) = [line for line in skill_model.check(text_of(model()), script, names) if "while the source is loaded" in line]
    assert "`run` is called while the source is loaded and calls the tool `move_to_joints` through `turn` through `press_execute`" in line
    # Constants computed by functions that call no tool are no finding.
    assert skill_model.check(text_of(model()), PROGRAM + "\n\ndef double(x):\n    return 2 * x\n\n\nTWICE = double(RAISED)\n", names) == []


def test_a_required_condition_on_a_learned_basis_is_noted_not_refused(tmp_path):
    changed = model()
    changed["skills"][0]["conditions"][0]["kind"] = "required"
    assert skill_model.check(text_of(changed), PROGRAM, tools(tmp_path)) == []
    assert "used as `advisory`" in skill_model.notes(text_of(changed), PROGRAM)[0]


# ---------------------------------------------------------------------- the composed program
def test_the_composed_program_names_the_declaration_the_ordering_and_the_bounds():
    text = text_of(model())
    guided = skill_model.compose(PROGRAM, text, ordering="guided", bounds=Bounds())
    neutral = skill_model.compose(PROGRAM, text, ordering="neutral", bounds=Bounds())
    assert guided.startswith(PROGRAM.rstrip()) and skill_model.sha256_of(text) in guided
    assert "result = run_skill_model({'observe': observe, 'goal': goal_reached, 'finish': None" in guided
    assert "'support': 2, 'counterexamples': 0" in guided  # claims go by the number of their records
    assert "'completion': None, 'deviation': press_deviation" in guided
    differing = [(a, b) for a, b in zip(guided.splitlines(), neutral.splitlines(), strict=True) if a != b]
    assert len(differing) == 1 and "'ordering': 'guided'" in differing[0][0] and "'ordering': 'neutral'" in differing[0][1]
    other = copy.deepcopy(model())
    other["skills"][0]["conditions"][0]["scope"] = "another text"
    assert skill_model.compose(PROGRAM, text_of(other), ordering="guided", bounds=Bounds()) != guided  # a changed text is a changed bundle
    with pytest.raises(ValueError):
        skill_model.compose(PROGRAM, text, ordering="best", bounds=Bounds())


ACCOUNT = PROGRAM + """

def conclude(facts, history, end):
    return {"task": "complete" if end["goal_observed"] else "incomplete", "requirements": [], "revision_request": None,
            "evidence": "skills run: " + ", ".join(entry["skill"] for entry in history)}
"""


def test_a_declaration_may_name_the_models_own_account_and_one_without_it_composes_as_before(tmp_path):
    plain_text = text_of(model())
    before = skill_model.compose(PROGRAM, plain_text, ordering="guided", bounds=Bounds())
    assert "conclude" not in before  # no entry is written for a declaration that names none
    assert skill_model.compose(PROGRAM, text_of({**model(), "conclude": None}), ordering="guided", bounds=Bounds()).splitlines()[-1] == before.splitlines()[-1]
    named = {**model(), "conclude": "conclude"}
    assert skill_model.check(text_of(named), ACCOUNT, tools(tmp_path)) == []
    assert "'conclude': conclude" in skill_model.compose(ACCOUNT, text_of(named), ordering="guided", bounds=Bounds())
    assert any("defines no function `conclude`" in line for line in skill_model.check(text_of(named), PROGRAM, tools(tmp_path)))
    wrong = PROGRAM + "\n\ndef conclude(facts):\n    return {}\n"
    assert any("it is called as `conclude(facts, history, end)`" in line for line in skill_model.check(text_of(named), wrong, tools(tmp_path)))


def test_a_skill_may_declare_a_pool_and_a_declaration_without_one_composes_as_before(tmp_path):
    """Framework 0.18.0 (the user's instruction of 2026-11-19, PROJECT.md D59, item 4): a skill whose generator
    returns its whole bounded pool, which the planner restricts. Written into the composed program only where a
    declaration says it: the program composed from a declaration without the entry is what it was, to the byte."""
    before = skill_model.compose(PROGRAM, text_of(model()), ordering="guided", bounds=Bounds())
    assert "'pool'" not in before
    unpooled = copy.deepcopy(model())
    unpooled["skills"][0]["pool"] = False
    assert skill_model.compose(PROGRAM, text_of(unpooled), ordering="guided", bounds=Bounds()).splitlines()[-1] == before.splitlines()[-1]
    pooled = copy.deepcopy(model())
    pooled["skills"][0]["pool"] = True
    assert skill_model.check(text_of(pooled), PROGRAM, tools(tmp_path)) == []
    composed = skill_model.compose(PROGRAM, text_of(pooled), ordering="guided", bounds=Bounds())
    assert composed.count("'pool': True") == 1 and "'name': 'press', 'pool': True" in composed.replace("'candidates': press_candidates, ", "")
    told = skill_model.declared_summary(pooled)
    assert told["skills"][0]["pool"] is True and "pool" not in told["skills"][1] and "pool" not in skill_model.declared_summary(model())["skills"][0]
    wrong = copy.deepcopy(model())
    wrong["skills"][0]["pool"] = "yes"
    assert any("pool: true or false" in line for line in skill_model.check(text_of(wrong), PROGRAM, tools(tmp_path)))


def test_a_skill_may_declare_a_validation_and_a_declaration_without_one_composes_as_before(tmp_path):
    """Framework 0.19.0 (the user's instruction of 2026-11-19, about 23:50 CST, PROJECT.md D60): a skill may name a
    function that says whether the motions of a step are validated. Written into the composed program only where a
    declaration names it, so that the program composed from a declaration without it is what it was, to the byte."""
    before = skill_model.compose(PROGRAM, text_of(model()), ordering="guided", bounds=Bounds())
    assert "'validate'" not in before
    program = PROGRAM + "\n\ndef press_validate(facts, binding):\n    return {'status': 'validated', 'evidence': 'nothing is in the way of a joint'}\n"
    named = copy.deepcopy(model())
    named["skills"][0]["validate"] = "press_validate"
    assert skill_model.check(text_of(named), program, tools(tmp_path)) == []
    composed = skill_model.compose(program, text_of(named), ordering="guided", bounds=Bounds())
    assert composed.count("'validate': press_validate") == 1
    assert skill_model.declared_summary(named)["skills"][0]["validate"] is True and "validate" not in skill_model.declared_summary(model())["skills"][0]
    assert any("defines no function `press_validate`" in line for line in skill_model.check(text_of(named), PROGRAM, tools(tmp_path)))
    wrong = PROGRAM + "\n\ndef press_validate(facts):\n    return {}\n"
    assert any("it is called as `validate(facts, binding)`" in line for line in skill_model.check(text_of(named), wrong, tools(tmp_path)))
    for bad in (True, 3, ""):
        broken = copy.deepcopy(model())
        broken["skills"][0]["validate"] = bad
        assert any("validate" in line for line in skill_model.check(text_of(broken), program, tools(tmp_path)))


def test_the_search_policy_is_written_into_the_composed_program_only_when_one_is_given():
    """The policy of a search is versioned by itself: it is an entry of its own beside the ordering and the bounds, and
    a program composed without one is, to the byte, the program of framework 0.18.0."""
    from friday_agent.isolation.planner import SearchPolicy

    before = skill_model.compose(PROGRAM, text_of(model()), ordering="guided", bounds=Bounds())
    assert skill_model.compose(PROGRAM, text_of(model()), ordering="guided", bounds=Bounds(), policy=None) == before
    assert skill_model.compose(PROGRAM, text_of(model()), ordering="guided", bounds=Bounds(), policy=SearchPolicy()) == before
    second = skill_model.compose(PROGRAM, text_of(model()), ordering="guided", bounds=Bounds(), policy=SearchPolicy(version=2, max_validations=8))
    assert "'policy': {'version': 2, 'max_validations': 8}" in second.splitlines()[-1]
    assert second.splitlines()[:-1] == before.splitlines()[:-1]  # nothing else differs: one line tells the two bundles apart
    with pytest.raises(TypeError):
        skill_model.compose(PROGRAM, text_of(model()), ordering="guided", bounds=Bounds(), policy={"version": 2, "max_validations": 8})


def test_an_episode_under_policy_2_validates_before_it_executes(tmp_path):
    from friday_agent.isolation.planner import SearchPolicy

    rig = Rig(tmp_path)
    program = PROGRAM + "\n\ndef press_validate(facts, binding):\n    return {'status': 'validated', 'evidence': 'nothing is in the way of a joint'}\n"
    named = copy.deepcopy(model())
    named["skills"][0]["validate"] = "press_validate"

    report = _run(rig, program, named, policy=SearchPolicy(version=2, max_validations=4))

    assert report.valid, report.invalid_reasons
    trace = _trace(rig)
    assert trace[0]["search_policy"] == {"version": 2, "max_validations": 4}
    told = [item for row in trace if row["kind"] == "search" for item in row["validations"]]
    assert told and all(item["skill"] == "press" and item["status"] == "validated" for item in told)
    assert trace[-1]["kind"] == "end" and trace[-1]["goal_observed"] is True and trace[-1]["counters"]["validations"] == len(told)


def test_an_episode_with_a_pool_records_what_its_generator_returned(tmp_path):
    rig = Rig(tmp_path)
    pooled = copy.deepcopy(model())
    pooled["skills"][0]["pool"] = True

    report = _run(rig, PROGRAM, pooled)

    assert report.valid, report.invalid_reasons
    trace = _trace(rig)
    search = next(row for row in trace if row["kind"] == "search")
    told = [entry for entry in search["passes"][0]["generation"] if entry["skill"] == "press"]
    assert told and told[0]["asked"] == Bounds().max_candidates and [item["rank"] for item in told[0]["pool"]] == [0, 1]
    assert trace[-1]["kind"] == "end" and trace[-1]["counters"]["pool_generator_calls"] >= 1 and trace[-1]["goal_observed"] is True


def test_the_account_of_a_model_is_a_row_of_the_public_trace_and_part_of_the_programs_result(tmp_path):
    rig = Rig(tmp_path)

    report = _run(rig, ACCOUNT, {**model(), "conclude": "conclude"})

    assert report.valid, report.invalid_reasons
    trace = _trace(rig)
    assert [row["kind"] for row in trace][-2:] == ["end", "conclusion"]
    assert trace[-1]["task"] == "complete" and trace[-1]["evidence"] == "skills run: raise_arm, press" and trace[-1]["error"] is None
    assert dict(report.program.result)["conclusion"]["task"] == "complete"
    assert report.sealed["sent_steps"] == 2 + 10 + 10  # the account sent no control step (0.05 rad a skill, at 0.005 rad a step)


def test_the_summary_of_a_declaration_names_no_function():
    told = skill_model.declared_summary(model())
    assert told["skills"][0]["conditions"][0] == {"name": "raised", "kind": "advisory", "basis": "learned", "support": 2, "counterexamples": 0}
    assert told["skills"][0]["roles"] == ["joint"] and told["skills"][1]["effects"][0]["needed_by"] == ["press.raised"]
    assert "goal_reached" not in json.dumps(told)


# --------------------------------------------------------------- one episode in the worker
def _run(rig: Rig, source: str, model_mapping: dict | None = None, ordering: str = "guided", policy=None, **bounds):
    composed = skill_model.compose(
        source, text_of(model_mapping if model_mapping is not None else model()), ordering=ordering, bounds=Bounds(**bounds), policy=policy
    )
    return run_episode(
        adapter=rig.adapter,
        task_ref=rig.task_ref,
        seed=1,
        program_source=composed,
        process_limits=ProcessLimits(program_s=60.0, monitor_callback_s=30.0),
        planner=True,
    )


def _trace(rig: Rig) -> list[dict]:
    return [row["planner"] for row in rig.recorder.events if row["event"] == PLANNER_EVENT]


def test_an_episode_of_a_skill_model_composes_two_skills_and_records_its_trace(tmp_path):
    rig = Rig(tmp_path)

    report = _run(rig, PROGRAM)

    assert report.valid, report.invalid_reasons
    assert report.program.ok, report.program.error
    result = dict(report.program.result)
    assert result["goal_observed"] is True and [list(plan) for plan in result["plans"]] == [["raise_arm", "press"], ["press"]]
    trace = _trace(rig)
    kinds = [row["kind"] for row in trace]
    assert kinds == ["start", "observation", "search", "step_start", "observation", "step", "search", "step_start", "observation", "step", "goal_observed", "end"]
    search = trace[2]
    assert [step["skill"] for step in search["chosen"]["steps"]] == ["raise_arm", "press"] and search["why"].startswith("guided ordering")
    direct = [row for row in search["passes"][0]["considered"] if row["skill"] == "press" and not row["after"]]
    assert {row["binding"]["roles"]["joint"] for row in direct} == {"second", "third"}
    assert all(row["conditions"][0]["status"] == "fails" and row["estimate"] < search["chosen"]["estimate"] for row in direct)
    assert search["chosen"]["steps"][1]["binding"]["roles"] == {"joint": "second"}  # the joint its records speak for
    first = trace[5]
    assert first["skill"] == "raise_arm" and first["judgement"] == "as_predicted"
    assert first["effects"][0]["fact"] == "angle" and first["effects"][0]["verdict"] == "confirmed"
    # The planner's entry is in the program's own trace and is not a call the host served.
    calls = [call["tool"] for call in next(row for row in rig.recorder.events if row["event"] == "program_end")["calls"]]
    assert calls[-1] == "run_skill_model" and calls.count("move_to_joints") == 2
    assert report.sealed["termination_reason"] == "program_end" and report.sealed["sent_steps"] == 2 + 10 + 10


def test_the_same_hand_over_under_the_neutral_ordering_is_another_bundle_and_tries_the_short_sequence_first(tmp_path):
    guided, neutral = Rig(tmp_path / "a"), Rig(tmp_path / "b")
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    first = _run(guided, PROGRAM)
    second = _run(neutral, PROGRAM, ordering="neutral")
    assert first.manifest["bundle_hash"] != second.manifest["bundle_hash"]
    assert [list(plan) for plan in dict(second.program.result)["plans"]][0] == ["press"]
    steps = [row for row in _trace(neutral) if row["kind"] == "step"]
    assert steps[0]["skill"] == "press" and steps[0]["judgement"] == "failed"  # predicted pressed, observed not
    assert dict(second.program.result)["counters"]["revisions"] >= 1 and dict(first.program.result)["counters"]["revisions"] == 0


def test_a_source_that_calls_a_tool_while_it_is_loaded_is_stopped_by_the_gate(tmp_path):
    rig = Rig(tmp_path)

    report = _run(rig, PROGRAM + "\nSTART = joints()\n")

    assert report.valid, report.invalid_reasons  # the episode stands; the program failed
    assert report.program.ok is False and "no tool is available while the source is loaded" in report.program.error.message
    assert report.sealed["sent_steps"] == 2  # the settle steps only


def test_a_control_step_asked_for_during_the_search_is_refused_and_the_episode_goes_on(tmp_path):
    rig = Rig(tmp_path)
    source = PROGRAM.replace(
        'def raised(facts, binding):\n', 'def raised(facts, binding):\n    move_to_joints(joints())\n', 1
    )

    report = _run(rig, source)

    assert report.valid, report.invalid_reasons
    trace = _trace(rig)
    condition = next(row for row in trace[2]["passes"][0]["considered"] if row["skill"] == "press")["conditions"][0]
    assert condition["status"] == "unknown" and "ToolRefused" in condition["evidence"] and "`search` phase" in condition["evidence"]
    assert dict(report.program.result)["counters"]["motion_calls_execution"] >= 1


def test_a_program_without_a_planner_cannot_send_notes_or_reach_the_planner(tmp_path):
    rig = Rig(tmp_path)
    report = run_episode(
        adapter=rig.adapter,
        task_ref=rig.task_ref,
        seed=1,
        program_source="result = run_skill_model({}, {})\n",
        process_limits=ProcessLimits(program_s=60.0, monitor_callback_s=30.0),
    )
    assert report.program.ok is False and "run_skill_model" in report.program.error.message


def test_a_declaration_of_the_monitor_ends_the_episode_and_the_planner_stops_with_its_trace_complete(tmp_path):
    from friday_agent.monitor_source import declare_monitor
    from support import valid_spec
    from test_run import MONITOR

    spec = valid_spec(window_and_conditions={"min_frames": 3, "angle_rad": 0.02})
    rig = Rig(tmp_path, monitors=((spec, declare_monitor(MONITOR)),))

    report = _run(rig, PROGRAM)

    assert report.valid, report.invalid_reasons
    assert (report.sealed["termination_reason"], report.sealed["declaration"]) == ("declared_done", "done")
    trace = _trace(rig)
    assert [row["kind"] for row in trace][-3:] == ["observation", "step", "end"]
    step, end = trace[-2], trace[-1]
    assert step["skill"] == "raise_arm" and step["episode_over"] is True  # the declaration came during the first skill
    assert end["why"] == "the episode ended" and end["counters"]["execution_attempts"] == 1
    assert report.program.ok and dict(report.program.result)["goal_observed"] is False
