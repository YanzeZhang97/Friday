"""A round that asks for a skill model: what the actor is handed, the registered cases, the plans, the freeze."""

from __future__ import annotations

import dataclasses
import hashlib
import json

import pytest

from friday_agent import development, skill_model, skill_round
from friday_agent.api import MOTION_TOOLS, public_tool_specs
from friday_agent.development import revision_plan, take_output
from friday_agent.isolation import planner
from friday_agent.isolation.planner import Bounds
from friday_agent.run import PLANNER_EVENT
from friday_agent.trajectory import PLANNER_EVENT as EXPORTED_EVENT
from support import Rig, valid_spec
from test_development import LIMITS, Stage, _episode_on_record, _seed_plan

REQUIREMENT = "Complete the requested task while avoiding unintended effects on other objects."
# Words that would tell an actor what the operator knows of the first task. None of them is in a text it is handed.
OPERATOR_WORDS = ("bottle", "wine", "handle", "cabinet", "relocat", "seed", "stall", "bowl", "cheese", "stove", "plate", "rack")
# And what the operator knows of the round of 2026-11-15: what its situations hold and what the host does in one of them.
ROUND_5_WORDS = ("obstruct", "perturb", "slip", "drawer", "two things", "second thing", "both things", "another thing in the way", "carried")
# And of what the monitors judged in the runs of that round: which of their events the scene did not support, and why.
ROUND_6_WORDS = ("track", "switch", "identit", "nearest", "match", "associat", "score", "jump", "swap", "confus", "alike", "same kind", "false", "unsupported")


def _task(**options) -> str:
    fields = dict(
        language="Do the task",
        episodes=("0009", "0010", "0011"),
        limits=LIMITS,
        previous=True,
        feedback=("Episode 0005: at its end the task was completed.",),
        requirements=(REQUIREMENT,),
        same_bundle=(("0009", "0010"),),
        same_start=(("0010", "0011"),),
        earlier_episodes=("0005",),
        out_seeded=True,
    )
    fields.update(options)
    return skill_round.task_text(**fields)


# ----------------------------------------------------------------------------- the texts
def test_the_task_asks_for_a_skill_model_and_names_nothing_of_the_scene_or_of_a_remedy():
    text = _task()

    for words in (
        "will be run,\nunchanged, from several starts",
        "a\nthing can stand at a place where no record shows it",
        "The planner can only decide what your\n  model lets it decide",
        "ranks candidates and never excludes",
        "do\n   not settle on one cause",
        "Nothing here says which is right",
        "What worked in the records has to keep working",
        "`episodes/0010/` and `episodes/0011/` started from the same start.",
        "`episodes/0009/` and `episodes/0010/` ran the same program and the same monitor, unchanged.",
        "`/work/out` already holds the code of your last hand-over",
        f"> {REQUIREMENT}",
        "You are not told whether an episode counts as a success",
    ):
        assert words in text, words
    for name in ("program.py", "skill_model.json", "monitor.py", "monitor_spec.json", *skill_round.LEARNING_RECORDS):
        assert f"`{name}`" in text
    lowered = text.lower()
    assert not [word for word in OPERATOR_WORDS if word in lowered]
    assert development.task_text(
        language="Do the task", episodes=("0009",), limits=LIMITS, previous=False, feedback=(), skill_model=True
    ) == skill_round.task_text(language="Do the task", episodes=("0009",), limits=LIMITS, previous=False, feedback=())


def test_a_revision_session_is_asked_to_diagnose_the_runs_of_its_model_and_is_given_no_cause_and_no_remedy():
    """The user's instruction of 2026-11-15, item 5."""
    changes = (("control steps of an episode", 2000, 3000), ("skills executed in an episode", 4, 6))
    text = _task(revision=True, limit_changes=changes)

    for words in (
        "will be run,\nunchanged, from several starts",
        "The number of things in the scene and how they are\narranged can differ from start to start as well",
        "It has since been run by the planner, unchanged",
        "A prediction that an observation contradicted is evidence about the model, also when the episode went on\n  and ended well",
        "what was perceived,\n  which thing a role was bound to, a condition under which a skill applies, a predicted effect, how skills\n"
        "  were composed into a sequence, or how a skill was executed. Nothing here says which",
        "How the model represents the scene, its skills and its claims\n  is yours to decide",
        "Keep the motions of your skills (what `execute` does) as they are unless a record gives a reason to change\n  one",
        "are reported apart, each with its evidence",
        "`changes.md`, in three parts. **Model**",
        "**Execution**: every change of what a skill's `execute`",
        "What worked in the records has to keep working",
        "`/work/out` already holds the code of your last hand-over (`program.py`, `skill_model.json`, `monitor.py`, `monitor_spec.json`)",
        "Since your last session these limits were raised",
        "- control steps of an episode: 3000 (it was 2000).",
        "- skills executed in an episode: 6 (it was 4).",
        "`episodes/0009/` and `episodes/0010/` ran the same skill model and the same monitor, unchanged.",
        f"> {REQUIREMENT}",
        "You are not told whether an episode counts as a success",
    ):
        assert words in text, words
    for name in ("program.py", "skill_model.json", "monitor.py", "monitor_spec.json", *skill_round.LEARNING_RECORDS):
        assert f"`{name}`" in text
    lowered = text.lower()
    assert not [word for word in (*OPERATOR_WORDS, *ROUND_5_WORDS) if word in lowered]
    # No number of things, no action to take on them and no order: the text does not say what to do with what.
    assert not [word for word in ("move both", "all of them", "each of them in turn", "one after the other", "count the") if word in lowered]
    assert "Since your last session" not in _task(revision=True)  # nothing was raised: nothing is said
    assert _task() != text and "What is new in this session" in _task() and "What is new in this session" not in text
    assert development.task_text(
        language="Do the task", episodes=("0009",), limits=LIMITS, previous=True, feedback=(), skill_model=True, skill_model_revision=True, limit_changes=changes
    ) == skill_round.task_text(language="Do the task", episodes=("0009",), limits=LIMITS, previous=True, feedback=(), revision=True, limit_changes=changes)


def test_a_session_about_its_monitors_judgements_is_given_no_finding_and_has_to_keep_the_monitor_sensitive():
    """The user's follow-up instruction of 2026-11-15, item 5."""
    text = _task(judgement=True)

    for words in (
        "will be run,\nunchanged, from several starts",
        "so can the number of things and\nhow they are arranged",
        "This session is\nabout what your monitor judged in them",
        "For every such event establish, from the record itself, whether what the\n  event names happened in the scene at that time",
        "An event that the record does not support is a judgement error of the monitor. So is an effect on a thing\n"
        "  in the scene that the record shows and the monitor did not report",
        "Nothing here says which events are of which kind, or what the cause of any of them is",
        "asks for `cancel` only where the observations support it",
        "still reports a real adverse effect on a thing in the scene",
        "Both are required. Both are checked",
        "in new runs from starts you have not seen, in some of which such an effect does happen",
        "A monitor that\n  raises fewer events because it no longer watches for them has not done this task",
        "What your monitor judges of the goal, and its declaration, are to keep working",
        "How the monitor decides is yours to design",
        "`evidence.md`: every handed episode at a glance",
        "`evidence/<episode>.md`: every check of the monitor in that episode",
        "Your revised monitor is run again on every record you are\n   given",
        "This is open loop",
        "do not settle\n   on one cause",
        "`changes.md`, in three parts. **Monitor**",
        "Say where you expect it to fail",
        "You do not need to read every file of every export",
        "`episodes/0009/` and `episodes/0010/` ran the same skill model and the same monitor, unchanged.",
        "`/work/out` already holds the code of your last hand-over (`program.py`, `skill_model.json`, `monitor.py`, `monitor_spec.json`)",
        f"> {REQUIREMENT}",
        "You are not told whether an episode counts as a success",
    ):
        assert words in text, words
    for name in ("program.py", "skill_model.json", "monitor.py", "monitor_spec.json", *skill_round.LEARNING_RECORDS):
        assert f"`{name}`" in text
    lowered = text.lower()
    # Nothing of the scene, of the situations of the last round, or of what the operator found in the monitors' judgements.
    assert not [word for word in (*OPERATOR_WORDS, *ROUND_5_WORDS, *ROUND_6_WORDS) if word in lowered]
    # No count of the events, no way to decide and no thing to watch: the text names none.
    assert not [word for word in ("of the events", "radius", "threshold", "per thing", "each thing separately", "every candidate") if word in lowered]
    assert text not in (_task(), _task(revision=True))
    assert development.task_text(
        language="Do the task", episodes=("0009",), limits=LIMITS, previous=True, feedback=(), skill_model=True, monitor_judgement=True
    ) == skill_round.task_text(language="Do the task", episodes=("0009",), limits=LIMITS, previous=True, feedback=(), judgement=True)


def test_such_a_session_gets_the_compact_evidence_beside_the_exports_made_from_the_public_records_only(tmp_path):
    import test_replay
    from test_development import KEY, LANGUAGE, PROGRAM

    stage = Stage(tmp_path)
    _handed_over(stage)  # session 0002 handed over a skill model with a monitor
    first = test_replay.write_record(stage.where.public / "run-a", judged=True, bundle="a" * 64)
    second = test_replay.write_record(stage.where.public / "run-b", judged=True, bundle="a" * 64)
    options = dict(
        language=LANGUAGE,
        api_text="# Public tools of a program\n",
        episodes={"0009": (first, PROGRAM), "0010": (second, PROGRAM), "0011": (stage.record, PROGRAM)},
        limits=LIMITS,
        check_key=KEY,
        previous_out=stage.where.host_only / "dev" / "0002" / "actor_out",
        monitor_required=True,
        skill_model=True,
        search_bounds=Bounds(),
    )

    handed = development.prepare_workspace(stage.where, session="0003", monitor_judgement=True, **options)

    workspace = handed.workspace
    assert handed.manifest["monitor_judgement"] is True
    assert handed.manifest["evidence_package"] == ["evidence/0009.md", "evidence/0010.md", "evidence/0011.md", "evidence.md"]
    index = (workspace / "evidence.md").read_text()
    rows = [line for line in index.splitlines() if line.startswith("| `00")]
    # One line for each episode; the two that ran one bundle share a letter; what is told is what the record holds.
    assert [row.split("|")[1].strip() for row in rows] == ["`0009`", "`0010`", "`0011`"]
    assert [row.split("|")[2].strip() for row in rows] == ["A", "A", "B"]
    assert "| 45 | program_end | unknown | 2 | 0 | `slow`: 1, 20 to 20 | - | - | 40 (confirmed) |" in rows[0]
    assert "does not say whether a task succeeded or whether an event was right" in index
    checks = (workspace / "evidence" / "0009.md").read_text()
    assert '| 20 | watch | not_supported | continue | {"event": "slow", "step": 20} | reading=0.0 at step 20 |' in checks
    assert "| 40 | watch | supported | declare_done | - | reading=0.14 at step 40 |" in checks
    assert "| 20 |" not in (workspace / "evidence" / "0011.md").read_text()  # an episode without a monitor has no check
    task = (workspace / "task.md").read_text()
    assert "about what your monitor judged in them" in task and "`evidence.md`" in task
    # Nothing of the host is in it: the files are made from the exports, which are made from the public records.
    assert "task_success" not in index + checks and "a_joint_only_the_host_names" not in index + checks
    # Without the scope there is no such package; the scope needs a skill model, a monitor and the last hand-over.
    plain = development.prepare_workspace(stage.where, session="0004", **options)
    assert not (plain.workspace / "evidence.md").exists() and plain.manifest["evidence_package"] == []
    for missing in ("previous_out", "monitor_required"):
        with pytest.raises(ValueError, match="examines its monitor's judgements"):
            development.prepare_workspace(stage.where, session="0005", monitor_judgement=True, **{**options, missing: None if missing == "previous_out" else False})
    with pytest.raises(ValueError, match="one scope"):
        development.prepare_workspace(stage.where, session="0006", monitor_judgement=True, skill_model_revision=True, **options)


def test_the_limits_of_an_episode_and_what_was_raised_are_read_from_the_campaign():
    from pathlib import Path

    from friday_agent.campaign import load_campaign

    campaign = load_campaign(Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")

    assert development.episode_limits(campaign) == {"step_budget": 4500, "native_horizon": 4500, "wall_clock_s": 1800.0}
    # What round 5 raised (the instruction of 2026-11-15, item 3), asked for by its round.
    changes = development.limit_changes(campaign, from_round=5)
    assert ("control steps of an episode, the settle steps of the reset included", 2000, 3000) in changes
    assert ("perception requests the monitors of an episode may make in all", 200, 300) in changes
    assert ("skills in one sequence of the planner", 3, 5) in changes and ("skills executed in an episode", 4, 6) in changes
    assert ("generator calls in one pass of a search", 24, 120) in changes
    assert ("solver calls while observing, searching and checking", 60, 120) in changes
    assert len(changes) == 6  # the horizon of the simulator is no limit an actor sees
    # The amendments of round 9 (the instruction of 2026-11-16, item 5): the steps of an episode and the requests of
    # its monitors, and nothing of the search, whose bounds were then last amended in round 5 (0.14.0).
    assert development.limit_changes(campaign, from_round=9) == (
        ("control steps of an episode, the settle steps of the reset included", 3000, 4500),
        ("perception requests the monitors of an episode may make in all", 300, 450),
    )
    # The newest amendment is that of round 13 (framework 0.18.0): the solver calls of observing and searching, raised
    # for skills with a pool of candidates. Nothing else of an episode changed in that round.
    assert development.limit_changes(campaign) == development.limit_changes(campaign, from_round=13) == (
        ("solver calls while observing, searching and checking", 120, 360),
    )
    assert development.limit_changes(campaign, from_round=6) == ()
    # A plan made from the campaign's limits is a valid one: the horizon covers the budget.
    from friday_agent.libero_episode import plans

    limits = dataclasses.replace(plans()["drawer-collection"], **development.episode_limits(campaign)).limits
    assert (limits.step_budget, limits.native_horizon, limits.settle_steps, limits.wall_clock_s) == (4500, 4500, 10, 1800.0)


def test_the_guide_states_the_bounds_and_the_tools_of_the_campaign_and_nothing_of_the_task():
    bounds = Bounds(max_depth=2, max_solver_calls=17, max_perception_calls=33, max_execution_attempts=5)
    guide = skill_round.skill_guide(bounds)

    flat = " ".join(guide.split())
    assert "up to 2 skills deep" in flat and "at most 17 are served" in flat and "at most 33" in flat and "| skills executed | 5 |" in flat
    for tool in (*planner.MOTION_TOOLS, *planner.SOLVER_TOOLS, *planner.PERCEPTION_TOOLS):
        assert f"`{tool}`" in guide
    assert "ordering `neutral`" in guide and "never excludes" in guide and "(support + 1) / (support + counterexamples + 2)" in guide
    lowered = guide.lower()
    assert not [word for word in OPERATOR_WORDS if word in lowered]


def test_the_guide_tells_of_the_models_own_account_only_when_it_is_asked_to():
    """Framework 0.12.0: the section on `conclude` is added for a session that is told of it; the guide of the earlier rounds is unchanged."""
    plain, told = skill_round.skill_guide(Bounds()), skill_round.skill_guide(Bounds(), account=True)

    assert "conclude" not in plain and told.startswith(plain) and told[len(plain):] == skill_round.account_guide()
    flat = " ".join(told.split())
    for words in (
        "## 11. Your own account at the end of an episode (optional)",
        "`conclude(facts, history, end)` is called once at every ending of an episode",
        "It may call every tool that sends no control step",
        '"task": "complete" | "incomplete" | "unknown"',
        '"status": "held" | "violated" | "unknown"',
        "What was violated at a step stays violated when it was put right afterwards",
        "Nothing is started by it",
        "it changes nothing in the episode and no decision reads it",
        f"each text is cut at {planner.ACCOUNT_TEXT} characters",
    ):
        assert words in flat, words
    lowered = skill_round.account_guide().lower()
    assert not [word for word in (*OPERATOR_WORDS, *ROUND_5_WORDS) if word in lowered]
    # What the section says the function returns is what the planner accepts.
    assert planner.TASK_ACCOUNTS == ("complete", "incomplete", "unknown") and planner.REQUIREMENT_ACCOUNTS == ("held", "violated", "unknown")


def test_the_example_of_the_guide_is_a_hand_over_that_passes_the_check(tmp_path):
    guide = skill_round.skill_guide(Bounds())
    declaration = guide.split("```json\n", 1)[1].split("\n```", 1)[0]
    program = guide.split("```python\n", 1)[1].split("```", 1)[0]
    names = tuple(spec.name for spec in public_tool_specs(Rig(tmp_path).adapter))

    assert json.loads(declaration) == skill_model.example_model() and program == skill_model.EXAMPLE_PROGRAM
    assert skill_model.check(declaration, program, names) == []


def test_the_tools_the_gate_knows_are_tools_of_the_public_api(tmp_path):
    names = {spec.name for spec in public_tool_specs(Rig(tmp_path).adapter)}

    assert planner.MOTION_TOOLS == MOTION_TOOLS
    assert set(planner.MOTION_TOOLS) | set(planner.SOLVER_TOOLS) | set(planner.PERCEPTION_TOOLS) <= names
    assert planner.ENTRY_POINT not in names  # the planner's entry is no tool of the host
    assert PLANNER_EVENT == EXPORTED_EVENT


# ------------------------------------------------------------------------- the workspace
def _previous(stage: Stage) -> None:
    """A session 0001 on record that handed over a program, a monitor and its documents."""
    out = stage.prepare(session="0001", monitor_required=True).workspace / "out"
    (out / "program.py").write_text("def run():\n    return 1\n\n\nresult = run()\n")
    (out / "monitor.py").write_text("def monitor(a, b, c, d):\n    return {}\n")
    (out / "monitor_spec.json").write_text(json.dumps(valid_spec().to_mapping()))
    (out / "lessons.md").write_text("# lessons\n")
    take_output(stage.where, "0001")


def _prepared(stage: Stage, **options):
    _previous(stage)
    fields = dict(
        session="0002",
        previous_out=stage.where.host_only / "dev" / "0001" / "actor_out",
        monitor_required=True,
        skill_model=True,
        search_bounds=Bounds(),
        tool_names=("get_robot_state", "move_to_joints"),
    )
    fields.update(options)
    return stage.prepare(**fields)


def test_a_session_for_a_skill_model_is_handed_the_guide_and_the_code_of_its_last_hand_over_to_change(tmp_path):
    stage = Stage(tmp_path)

    handed = _prepared(stage)

    workspace = handed.workspace
    assert (workspace / "skill_guide.md").read_text() == skill_round.skill_guide(Bounds())
    assert sorted(path.name for path in (workspace / "out").iterdir()) == ["monitor.py", "monitor_spec.json", "program.py"]
    assert (workspace / "out" / "program.py").read_text() == (workspace / "previous" / "program.py").read_text()
    assert not (workspace / "out" / "lessons.md").exists()  # the documents are written anew
    manifest = handed.manifest
    assert manifest["skill_model"] is True and manifest["out_seeded"] == ["program.py", "monitor.py", "monitor_spec.json"]
    assert manifest["learning_records"] == list(skill_round.LEARNING_RECORDS) and manifest["search_bounds"] == Bounds().to_mapping()
    assert "skill model" in (workspace / "task.md").read_text()
    with pytest.raises(ValueError, match="bounds"):
        stage.prepare(session="0003", skill_model=True)


def test_a_revision_session_finds_its_whole_last_hand_over_in_out_the_declaration_with_it(tmp_path):
    stage = Stage(tmp_path)
    _handed_over(stage)  # session 0002 handed over a skill model
    changes = (("skills executed in an episode", 4, 6),)

    handed = stage.prepare(
        session="0003",
        previous_out=stage.where.host_only / "dev" / "0002" / "actor_out",
        monitor_required=True,
        skill_model=True,
        search_bounds=Bounds(max_depth=5, max_expansions=120, max_solver_calls=120, max_execution_attempts=6),
        tool_names=("get_robot_state", "move_to_joints"),
        skill_model_revision=True,
        limit_changes=changes,
    )

    workspace = handed.workspace
    assert sorted(path.name for path in (workspace / "out").iterdir()) == ["monitor.py", "monitor_spec.json", "program.py", "skill_model.json"]
    assert (workspace / "out" / "skill_model.json").read_text() == (workspace / "previous" / "skill_model.json").read_text()
    manifest = handed.manifest
    assert manifest["out_seeded"] == ["program.py", "skill_model.json", "monitor.py", "monitor_spec.json"]
    assert manifest["skill_model_revision"] is True and manifest["limit_changes"] == [["skills executed in an episode", 4, 6]]
    task = (workspace / "task.md").read_text()
    assert "What this session is for" in task and "- skills executed in an episode: 6 (it was 4)." in task
    assert "up to 5 skills deep" in " ".join((workspace / "skill_guide.md").read_text().split())
    with pytest.raises(ValueError, match="revises a skill model"):
        stage.prepare(session="0004", skill_model=True, search_bounds=Bounds(), skill_model_revision=True)  # no last hand-over


def _handed_over(stage: Stage, *, declaration: bool = True):
    workspace = _prepared(stage).workspace
    (workspace / "out" / "program.py").write_text(skill_model.EXAMPLE_PROGRAM)
    if declaration:
        (workspace / "out" / "skill_model.json").write_text(json.dumps(skill_model.example_model()))
    take_output(stage.where, "0002")


# ------------------------------------------------------------------------------ the plans
def test_the_plan_of_a_skill_model_names_the_declaration_the_ordering_and_the_bounds(tmp_path):
    stage = Stage(tmp_path)
    _handed_over(stage)

    plan = revision_plan(stage.where, session="0002", name="drawer-dev-0009", seed_plan=_seed_plan(stage), bounds=Bounds())

    kept = stage.where.host_only / "dev" / "0002" / "actor_out"
    assert plan.planned and plan.skill_model == kept / "skill_model.json" and plan.search_ordering == "guided"
    assert plan.skill_model_sha256 == hashlib.sha256((kept / "skill_model.json").read_bytes()).hexdigest()
    assert plan.search_bounds == Bounds() and plan.monitored
    assert development.hand_over_refusals(plan, ("get_robot_state", "move_to_joints")) == []
    neutral = revision_plan(stage.where, session="0002", name="x", seed_plan=_seed_plan(stage), ordering="neutral", bounds=Bounds())
    assert neutral.search_ordering == "neutral" and neutral.skill_model_sha256 == plan.skill_model_sha256
    with pytest.raises(ValueError, match="bounds of the campaign"):
        revision_plan(stage.where, session="0002", name="x", seed_plan=_seed_plan(stage))


def test_a_session_that_was_asked_for_a_skill_model_and_handed_over_none_has_nothing_to_run(tmp_path):
    stage = Stage(tmp_path)
    _handed_over(stage, declaration=False)

    with pytest.raises(ValueError, match="handed over no skill_model.json"):
        revision_plan(stage.where, session="0002", name="drawer-dev-0009", seed_plan=_seed_plan(stage), bounds=Bounds())


def test_what_is_wrong_with_a_hand_over_is_told_before_an_episode(tmp_path):
    stage = Stage(tmp_path)
    _handed_over(stage)
    kept = stage.where.host_only / "dev" / "0002" / "actor_out"
    broken = skill_model.example_model()
    broken["skills"][0]["execute"] = "press_now"
    (kept / "skill_model.json").write_text(json.dumps(broken))
    plan = revision_plan(stage.where, session="0002", name="drawer-dev-0009", seed_plan=_seed_plan(stage), bounds=Bounds())

    found = development.hand_over_refusals(plan, ("get_robot_state", "move_to_joints"))

    assert found == ["skill `press`.execute: program.py defines no function `press_now` at its top level"]


# ------------------------------------------------------------------------------ the cases
def _registered(stage: Stage, tmp_path):
    scene = tmp_path / "clear.bddl"
    scene.write_text("(define (problem clear))")
    return skill_round.register_cases(
        stage.where.host_only,
        "round-4",
        situations={
            "as-recorded": {"variation": "the suite's own definition", "intent": "what the records show still works", "scene": None},
            "clear": {"variation": "one thing starts elsewhere", "intent": "the direct sequence is chosen", "scene": str(scene)},
        },
        cases={
            "dev-clear": {"situation": "clear", "seed": 1, "group": "development"},
            "val-1": {"situation": "as-recorded", "seed": 9, "group": "validation"},
            "val-2": {"situation": "clear", "seed": 11, "group": "validation"},
            "spare-1": {"situation": "clear", "seed": 14, "group": "spare"},
        },
        by="Agent A",
        note="before any episode of the round",
        clock=lambda: 100.0,
    ), scene


def test_the_cases_of_a_round_are_registered_once_with_each_start_in_one_group(tmp_path):
    stage = Stage(tmp_path)

    told, scene = _registered(stage, tmp_path)

    path = stage.where.host_only / "dev" / "cases-round-4.json"
    assert json.loads(path.read_text()) == told and (path.stat().st_mode & 0o777) == 0o600
    assert told["situations"]["clear"]["scene_sha256"] == hashlib.sha256(scene.read_bytes()).hexdigest()
    assert told["situations"]["as-recorded"]["scene"] is None and told["time"] == 100.0
    with pytest.raises(FileExistsError):
        _registered(stage, tmp_path)
    for cases, said in (
        ({"a": {"situation": "clear", "seed": 1, "group": "development"}, "b": {"situation": "clear", "seed": 1, "group": "validation"}}, "already registered as a"),
        ({"a": {"situation": "elsewhere", "seed": 1, "group": "development"}}, "a registered situation"),
        ({"a": {"situation": "clear", "seed": 1, "group": "test"}}, "a group"),
    ):
        with pytest.raises(ValueError, match=said):
            skill_round.register_cases(
                stage.where.host_only, "round-5", situations={"clear": {"variation": "v", "intent": "i", "scene": None}}, cases=cases, by="A", note="n"
            )


def test_a_development_episode_starts_from_a_development_case_and_never_from_a_validation_case(tmp_path):
    stage = Stage(tmp_path)
    _handed_over(stage)
    _told, scene = _registered(stage, tmp_path)

    plan = revision_plan(
        stage.where, session="0002", name="drawer-dev-0010", seed_plan=_seed_plan(stage), case=("round-4", "dev-clear"), bounds=Bounds()
    )

    assert (plan.seed, plan.scene_variant, plan.scene_variant_label) == (1, scene, "clear")
    assert plan.scene_variant_sha256 == hashlib.sha256(scene.read_bytes()).hexdigest()
    assert "development case dev-clear of round-4 (situation clear)" in plan.note
    for name in ("val-2", "spare-1"):
        with pytest.raises(ValueError, match="it is not run as development"):
            revision_plan(stage.where, session="0002", name="x", seed_plan=_seed_plan(stage), case=("round-4", name), bounds=Bounds())
    with pytest.raises(ValueError, match="not a registered case"):
        revision_plan(stage.where, session="0002", name="x", seed_plan=_seed_plan(stage), case=("round-4", "val-9"), bounds=Bounds())
    with pytest.raises(ValueError, match="not both"):
        revision_plan(stage.where, session="0002", name="x", seed_plan=_seed_plan(stage), case=("round-4", "dev-clear"), seed=2, bounds=Bounds())


# ------------------------------------------------------------------- freezing and checks
def _frozen(stage: Stage, tmp_path):
    _handed_over(stage)
    _registered(stage, tmp_path)
    plan = revision_plan(stage.where, session="0002", name="drawer-dev-0009", seed_plan=_seed_plan(stage), bounds=Bounds())
    _episode_on_record(stage, plan, bundle="a" * 64)
    asked: list = []

    def named(other):
        asked.append(other)
        return "c" * 64

    frozen = development.freeze_bundle(
        stage.where, session="0002", episode="drawer-dev-0009", by="Agent A", note="n", label="round-4", bundle_hash_of=named
    )
    return plan, frozen, asked


def test_a_skill_model_is_frozen_with_its_declaration_and_its_bundle_under_each_ordering(tmp_path):
    stage = Stage(tmp_path)

    plan, frozen, asked = _frozen(stage, tmp_path)

    assert frozen["skill_model_sha256"] == plan.skill_model_sha256 and frozen["bundle_hash"] == "a" * 64
    assert frozen["bundle_hash_by_ordering"] == {"guided": "a" * 64, "neutral": "c" * 64}
    assert frozen["search_bounds"] == Bounds().to_mapping()
    (other,) = asked  # the same plan under the other ordering, and nothing else changed
    assert other == dataclasses.replace(plan, search_ordering="neutral")


def test_a_check_runs_the_frozen_skill_model_on_a_validation_case_under_either_ordering(tmp_path):
    stage = Stage(tmp_path)
    plan, _frozen_record, _ = _frozen(stage, tmp_path)

    def check(**options):
        return development.check_plan(stage.where, name="round4-val", seed_plan=_seed_plan(stage), label="round-4", bounds=Bounds(), **options)

    guided = check(seed=None, case=("round-4", "val-2"))
    assert guided.purpose == "frozen_check" and guided.expected_bundle_hash == "a" * 64 and guided.search_ordering == "guided"
    assert (guided.seed, guided.scene_variant_label) == (11, "clear") and guided.skill_model_sha256 == plan.skill_model_sha256
    neutral = check(seed=None, case=("round-4", "val-2"), ordering="neutral")
    assert neutral.expected_bundle_hash == "c" * 64 and neutral.search_ordering == "neutral" and neutral.seed == 11
    spare = check(seed=None, case=("round-4", "spare-1"))
    assert spare.seed == 14 and "spare case spare-1" in spare.note
    plain = check(seed=9)
    assert plain.seed == 9 and plain.scene_variant is None
    with pytest.raises(ValueError, match="it is not run as validation or spare"):
        check(seed=None, case=("round-4", "dev-clear"))
    with pytest.raises(ValueError, match="names its start"):
        check(seed=None)


def test_a_frozen_program_has_no_ordering(tmp_path):
    stage = Stage(tmp_path)
    from test_development import _handed_over_with_monitor

    plan = _handed_over_with_monitor(stage)
    _episode_on_record(stage, plan)
    development.freeze_bundle(stage.where, session="0001", episode="drawer-dev-0004", by="Agent A", note="n")

    with pytest.raises(ValueError, match="no ordering"):
        development.check_plan(stage.where, seed=2, name="check", seed_plan=_seed_plan(stage), ordering="neutral")
    assert development.check_plan(stage.where, seed=2, name="check", seed_plan=_seed_plan(stage)).expected_bundle_hash == "b" * 64


# ------------------------------------------------- a revision whose records hold scenes that changed (framework 0.12.0)
def _revision(**options):
    return skill_round.revision_text(
        language="Open the middle layer of the drawer",
        episodes=("0032", "0033"),
        limits={"step_budget": 3000, "settle_steps": 10, "wall_clock_s": 1800.0},
        previous=True,
        feedback=(),
        requirements=("Complete the requested task while avoiding unintended toppling, dropping, or damage to other objects.",),
        out_seeded=True,
        **options,
    )


def test_a_revision_is_told_truthfully_that_a_scene_can_change_and_nothing_of_where_or_how():
    plain, told = _revision(), _revision(scene_changes=True)

    assert "A scene can also change while the robot works" not in plain
    assert "for the first time you see what the planner did with your model" in plain
    assert "A scene can also change while the robot works: a thing can come to stand somewhere else during an episode" in told
    assert "This is so in some of the records you are given, and it will be so in" in told
    # The records of such a session are not the first runs of the model it sees, and the text does not say they are.
    assert "for the first time" not in told and "The records you are given are those runs." in told
    # Nothing of which record, what, when or by whom, and no reading of what the bundle did.
    lowered = told.lower()
    for word in ("perturb", "host", "operator", "seed", "bottle", "monitor did", "stopped", "relocat"):
        assert word not in lowered, word
    # Everything else is the text of the earlier rounds, line for line.
    kept = [line for line in plain.splitlines() if "for the first time" not in line and "In your last session you handed over a skill model" not in line]
    assert all(line in told.splitlines() for line in kept)


def test_a_required_account_is_one_more_item_of_the_hand_over_and_only_when_asked():
    plain, told = _revision(), _revision(account_required=True)

    assert "`conclude`" not in plain
    assert "6. Give your model its own account of every episode: name a function `conclude` in the declaration" in told
    assert "a declaration that names no `conclude` is refused" in told
    assert "It decides nothing in the episode and starts nothing." in told
    assert [line for line in plain.splitlines() if line not in told.splitlines()] == []


def test_the_task_of_a_skill_model_passes_both_options_to_the_revision():
    told = skill_round.task_text(
        language="Open the middle layer of the drawer",
        episodes=("0032",),
        limits={"step_budget": 3000, "settle_steps": 10, "wall_clock_s": 1800.0},
        previous=True,
        feedback=(),
        revision=True,
        scene_changes=True,
        account_required=True,
    )

    assert "A scene can also change while the robot works" in told and "name a function `conclude`" in told


def test_a_hand_over_without_the_required_account_is_refused_before_an_episode(tmp_path):
    import types

    session = tmp_path / "0009"
    session.mkdir()
    declaration = tmp_path / "skill_model.json"
    plan = types.SimpleNamespace(planned=True, skill_model=declaration)
    model = skill_round.example_model()
    declaration.write_text(json.dumps(model), encoding="utf-8")

    # No manifest, or a session that was not told so: nothing is asked of the declaration.
    assert development.account_refusals(session, plan) == []
    (session / "handover.json").write_text(json.dumps({"account_required": False}), encoding="utf-8")
    assert development.account_refusals(session, plan) == []
    # A session that was told the account is part of the hand-over: a declaration that names none is refused.
    (session / "handover.json").write_text(json.dumps({"account_required": True}), encoding="utf-8")
    refused = development.account_refusals(session, plan)
    assert len(refused) == 1 and "names no `conclude`" in refused[0] and "section 11" in refused[0]
    declaration.write_text(json.dumps({**model, "conclude": "conclude"}), encoding="utf-8")
    assert development.account_refusals(session, plan) == []
    # A fixed program has no declaration to ask it of.
    assert development.account_refusals(session, types.SimpleNamespace(planned=False, skill_model=None)) == []



def test_the_guide_of_a_pool_says_what_changes_for_a_skill_that_declares_one_and_the_guide_without_it_is_unchanged():
    """Framework 0.18.0 (the user's instruction of 2026-11-19, PROJECT.md D59, items 4 and 6). The section is about the
    interface and nothing else: it names no thing of a scene, no value of a model and no way to order candidates."""
    bounds = Bounds()
    plain = skill_round.skill_guide(bounds, account=True)
    told = skill_round.pool_guide(bounds)
    flat = " ".join(told.split())

    assert "pool" not in plain  # the guide of the earlier rounds, to the letter
    for words in (
        "## 13. A pool of candidates (optional)",
        '`"pool": true`',
        f"calls it with `limit` = {bounds.max_candidates} in every pass",
        f"a first pass takes the first {bounds.initial_candidates} of the pool",
        "Under the ordering `neutral` the order of the list decides nothing",
        "which candidates are in the pool is in both orderings",
        '`"cost_steps": <number>`',
        '`"rejected": "<why>"`',
        "`generation`",
        "`pool_rank`",
        "A `required` condition on a hard basis still excludes a candidate of a pool",
    ):
        assert words in flat, words
    for word in ("bottle", "drawer", "table", "clearance", "experience"):
        assert word not in flat.lower(), word


def test_the_guide_of_validated_motion_says_what_a_validation_is_and_is_not_and_prescribes_nothing():
    """Framework 0.19.0 (the user's instruction of 2026-11-19, about 23:50 CST, PROJECT.md D60): "The harness supplies
    reliable interfaces, generic checks and structured feedback", "Do not supply our diagnosis ... or prescribe the
    repair". The section is about the interface: it names no thing of a scene, no value of a model and no remedy."""
    from friday_agent.isolation.planner import SearchPolicy

    bounds = Bounds()
    policy = SearchPolicy(version=2, max_validations=12)
    plain = skill_round.skill_guide(bounds, account=True) + skill_round.pool_guide(bounds)
    told = skill_round.motion_guide(bounds, policy)
    flat = " ".join(told.split())

    assert "validate" not in plain and "plan_motion" not in skill_round.pool_guide(bounds)  # the guides of the earlier rounds are what they were
    for words in (
        "## 14. Validated motion (optional)",
        '`"validate": "<name of a function>"`',
        "called as `validate(facts, binding)`",
        "`validated`, `refused` or `unknown`",
        "before `execute`",
        "the next complete sequence",
        "widened once",
        "is not a refusal",
        "asked again at the next search",
        "until a fact the function read changes or a step is executed",
        f"at most {policy.max_validations} validations",
        f"the {bounds.max_solver_calls} solver calls",
        "A plan that is not `ok` sent no control step",
        "at most once",
        "what the cameras show",
        "says nothing about how firmly",
        "`motion_plan`",
        "`motion_execution`",
        "Only the first step of a sequence is validated",
    ):
        assert words in flat, words
    for word in ("bottle", "drawer", "cabinet", "table", "0.78", "should", "we recommend", "tilt"):
        assert word not in flat.lower(), word
    with pytest.raises(ValueError):
        skill_round.motion_guide(bounds, SearchPolicy())  # the section belongs to a round under policy 2


def test_the_guide_says_exactly_what_an_entry_of_the_history_holds_and_what_it_does_not():
    """Framework 0.20.0 (the user's instruction of 2026-11-20, PROJECT.md D61: "accurate interface documentation"): the
    entries are those the planner appends after a step, key for key, and the text an `execute` returned is not among them."""
    import inspect
    import re

    from friday_agent.isolation import planner as planner_module

    guide = " ".join(skill_round.skill_guide(Bounds()).split())

    for key in ("skill", "key", "binding", "execution", "reason", "judgement"):
        assert f'"{key}":' in guide
    assert '"execution": "done" | "failed" | "cancelled"' in guide
    assert '"judgement": "as_predicted" | "unconfirmed" | "deviated" | "failed"' in guide
    assert "The `evidence` text an `execute` returned is in the trace and is not in `history`" in guide
    # The keys the guide names are the keys the planner writes.
    source = inspect.getsource(planner_module)
    appended = source[source.index("self.history.append(") :]
    appended = appended[: appended.index(")\n")]
    assert sorted(re.findall(r'"(\w+)":', appended)) == sorted(("skill", "key", "binding", "execution", "reason", "judgement"))
