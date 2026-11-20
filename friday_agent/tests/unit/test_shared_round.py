"""A skill package shared by two tasks: what a session is handed, the split of what it hands over, and what runs.

The package of these tests is the example of the guide (three joints of an arm) cut in two, as in the tests of the
reuse round. The two "tasks" are the same example under two names. Nothing here is a robot task.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import json

import pytest

from friday_agent import development, shared_round, skill_model, skill_package
from friday_agent.development import declaration_of_session, program_of_session, revision_plan, shared_refusals, take_output
from friday_agent.features import FeatureLimits
from friday_agent.isolation.planner import Bounds
from support import valid_spec
from test_development import KEY, LIMITS, PROGRAM, Stage, _episode_on_record, _seed_plan
from test_reuse_round import ARM, OWN, README, TOOLS, _registered
from test_skill_round import OPERATOR_WORDS, ROUND_5_WORDS, ROUND_6_WORDS

FEATURES = FeatureLimits(perception_requests_per_episode=450, perception_timeout_s=5.0, min_steps_between_perception_requests=5)
WORDS = (
    "Complete the requested task while avoiding unintended effects on other things.",
    "Cancellation alone is not successful recovery.",
)
ORIGIN = "Its code was selected, as it was, from what another actor wrote for the task `press`."
CHANGES = (
    ("control steps of an episode, the settle steps of the reset included", 3000, 4500),
    ("perception requests the monitors of an episode may make in all", 300, 450),
)
MONITOR = "def monitor(a, b, c, d):\n    return {}\n"


def _told(**options) -> str:
    fields = dict(
        tasks=(
            {"name": "press", "language": "Do the first task", "episodes": ["0031", "0032"], "own": False, "previous": True, "seeded": ["program.py", "skill_model.json"], "seed_note": "The host took out of `program.py` what the package holds.", "same_start": [["0031", "0032"]], "digest_only": ["0033"]},
            {"name": "lift", "language": "Do the second task", "episodes": ["0002"], "own": True, "previous": True, "seeded": ["program.py"]},
        ),
        limits={"step_budget": 4500, "settle_steps": 10, "wall_clock_s": 1800.0},
        package_files=("arm.py",),
        package_origin=ORIGIN,
        feature_limits=FEATURES,
        limit_changes=CHANGES,
        requirements=WORDS,
        framework_changes=("The result of a cancelled action carries what the monitor said.",),
    )
    fields.update(options)
    return shared_round.shared_text(**fields)


# ----------------------------------------------------------------------------- the texts
def test_the_task_asks_for_the_assumptions_first_and_gives_none_of_them():
    text = _told()
    flat = " ".join(text.split())

    for words in (
        'task `press`: the robot is told "Do the first task"',
        'task `lift`: the robot is told "Do the second task"',
        ORIGIN,
        "**one shared package** and, **for each task, what belongs to that task alone**",
        "Episodes 0031 and 0032 started from the same start.",
        "0033: further episodes of this task, handed as compact evidence alone (`evidence/digest/`)",
        "Say which assumptions limit where the shared package applies",
        "what is assumed; where",
        "what you predict the next runs will show if the revision is right, and what they would show if it is not",
        "Nothing here says which assumptions these are, how many there are, or how any of them is to be revised",
        "its parameters, how candidates are generated, its conditions, its predicted effects, how a skill is executed, its checks",
        "`out/assumptions.md`, before you change any code",
        "During an episode nothing calls you or any other model",
        "You are not told whether an episode counts as a success",
    ):
        assert words in flat, words
    for name in shared_round.SHARED_RECORDS:
        assert f"`out/{name}`" in text
    for heading in (*shared_round.REVISION_HEADINGS, *shared_round.ASSUMPTION_FIELDS):
        assert f"**{heading}**" in flat, heading
    # Nothing an operator knows of the tasks, of what a situation holds or of what a monitor judged is in the text.
    lowered = text.lower()
    assert not [word for word in (*OPERATOR_WORDS, *ROUND_5_WORDS, *ROUND_6_WORDS) if word in lowered]


def test_the_task_states_the_users_requirement_of_the_round_that_one_skill_is_shared_and_helpers_alone_are_not():
    flat = " ".join(_told().split())

    # The user's instruction of 2026-11-16, item 3: "Do not force the agent to call an unsuitable legacy function merely to
    # satisfy a reuse count. Equally, calling shared helpers alone should not count as reuse of the core manipulation skill."
    for words in (
        "What the tasks have in common has to be done, in every task, by the same skill of the shared package: the same entry of the declaration and the same code",
        "A skill of one task that calls helpers of the package is a skill of that task: it shares helpers, not the skill",
        "Nothing asks you to use a function that does not fit a task",
        "may differ from task to task",
        "Keep what worked",
    ):
        assert words in flat, words
    for words in WORDS:  # the requirements of every episode, as they were given
        assert f"> {words}" in _told()


def test_the_task_tells_the_limits_what_was_raised_and_that_a_monitors_own_share_is_not_changed_by_the_host():
    flat = " ".join(_told().split())

    for words in (
        "4500 control steps, the 10 settle steps of the reset included",
        "may make 450 perception requests in all",
        "control steps of an episode, the settle steps of the reset included: 4500 (it was 3000)",
        "perception requests the monitors of an episode may make in all: 450 (it was 300)",
        "nothing extends them while it runs",
        "the host does not change them when a limit changes",
        "the check that confirms a declaration included",
        "These are changes of the interfaces, made by the framework. They say nothing about any record.",
        "The result of a cancelled action carries what the monitor said.",
        "A scene can also change while the robot works",
        "also while an action of the robot is under way",
        "A monitor is what declares an episode complete",
    ):
        assert words in flat, words
    plain = " ".join(_told(limit_changes=(), framework_changes=()).split())
    assert "these limits were raised" not in plain and "What changed in the framework" not in plain


def test_a_later_session_is_told_that_its_hand_over_ran_and_reads_the_runs_against_its_own_predictions():
    first, later = " ".join(_told().split()), " ".join(_told(revision=True).split())

    assert "What you handed over in your last session, the shared package and the part of each task, has since been run, unchanged" in later
    assert "`previous/assumptions.md` and `previous/expected_outcomes.md`" in later and "`previous/`: everything you handed over in your last session" in later
    assert "the package as you handed it over last" in later and "a copy of the registered package" in first
    assert "has since been run, unchanged" not in first and "Say which assumptions limit" not in later


def test_a_session_after_a_refused_hand_over_is_told_that_nothing_ran_and_is_given_the_texts_of_the_check():
    later = " ".join(_told(revision=True, refused=True).split())

    assert "was refused by the check that is made before an episode, and none of it has run" in later
    assert "`refusals.md`: what the check before an episode said of your last hand-over" in later
    assert "The records you are given are those you were given before" in later and "has since been run, unchanged" not in later
    assert "refusals.md" not in _told(revision=True)


FOCUS = (
    "a bounded round focused on noticing what changes and responding to it.",
    "The harness provides the interfaces. Judgments and responses belong to the agent-generated artifacts.",
)


def test_a_later_session_can_be_told_what_the_round_is_for_in_the_users_words_and_reads_every_run_against_it():
    """The instruction of 2026-11-16, about 19:25 CST, item 3: "Ask it to diagnose the failure, identify unsupported
    assumptions, propose revisions, and predict their effects. ... It should explain which observations justify each
    change." The words of the round are the user's and are quoted; the text adds no cause, no run and no remedy."""
    raw = _told(revision=True, round_focus=FOCUS, read_against_requirements=True)
    later, plain = " ".join(raw.split()), " ".join(_told(revision=True).split())

    assert "## What this round is for, in the user's words" in raw and all(f"> {text}" in raw for text in FOCUS)
    assert "The harness is the framework. The agent-generated artifacts are what you hand over" in later
    assert raw.index("## What this round is for") < raw.index("## Requirements given by the user")
    assert "**Read every run against what the user requires as well**, whether or not it ended as you predicted" in later
    assert "what was observed, by what and at which control step" in later
    assert "Nothing here says which runs these are, what is not met in them, or how it is to be put right" in later
    assert "the skill model, the code that executes a skill and the monitors are all yours to change" in later
    assert "For every revision say which observations justify it and what you predict it changes in a run" in later
    assert "For every change, name the observations that justify it" in later
    # Without them a later session reads what it read before, to the letter.
    for words in ("What this round is for", "what the user requires as well", "which observations justify", "name the observations that justify"):
        assert words not in plain
    assert _told(revision=True, round_focus=(), read_against_requirements=False) == _told(revision=True)
    # The focus alone can be told to any session; the reading is of runs of the session's own hand-over.
    assert "## What this round is for, in the user's words" in _told(round_focus=FOCUS)
    with pytest.raises(ValueError, match="runs of its own hand-over"):
        _told(read_against_requirements=True)
    with pytest.raises(ValueError, match="runs of its own hand-over"):
        _told(revision=True, refused=True, read_against_requirements=True)


NOTES = (
    "The limit on perception requests is on what the monitors of an episode ask for.",
    "Every perception call is in the record with its wall-clock time.",
)


def test_a_session_can_be_told_more_about_the_limits_as_they_are_and_asked_to_name_what_an_interface_lacks():
    """The instruction of 2026-11-17, 01:28 CST (PROJECT.md D57), item 6: "The actor may revise choices supported by
    the existing documented interface and evidence, within the approved limits. ... If a genuinely missing generic
    interface blocks a justified approach, identify the exact limitation and the smallest proposed extension before
    expanding the scope." The notes are the operator's sentences about the limits as they are; the request to name a
    missing interface is general. Neither names a thing, a run, a cause, a value or a remedy."""
    raw = _told(revision=True, limit_notes=NOTES, interface_gaps=True)
    flat, plain = " ".join(raw.split()), _told(revision=True)

    assert "About these limits:" in raw and all(f"- {text}" in raw for text in NOTES)
    assert raw.index("The limits of an episode") < raw.index("About these limits:") < raw.index("## The monitor and the end of an episode")
    assert "Work with the interfaces as the guides describe them." in flat
    assert "do not work around it" in flat and "under the heading **Missing interface**" in flat
    assert "exactly what cannot be done and the smallest general extension that would provide it" in flat
    assert "hand over what the interfaces as they are support" in flat
    assert raw.index("About these limits:") < raw.index("Work with the interfaces as the guides describe them.")
    # Without them a session reads what it read before, to the letter.
    for words in ("About these limits", "Missing interface", "Work with the interfaces as the guides describe them"):
        assert words not in plain
    assert _told(revision=True, limit_notes=(), interface_gaps=False) == plain
    # Each can be told alone, and to a first session too.
    assert "About these limits:" in _told(limit_notes=NOTES) and "Missing interface" not in _told(limit_notes=NOTES)
    assert "Missing interface" in _told(interface_gaps=True) and "About these limits" not in _told(interface_gaps=True)
    with pytest.raises(ValueError, match="a note on the limits is a sentence"):
        _told(limit_notes=("",))


FACTS = (
    "Every call that takes a camera name takes either camera of the robot.",
    "A tool that sends no control step works on the frames of the last control step that was executed.",
)


def test_a_session_can_be_told_facts_of_the_interfaces_as_they_are_in_sentences_of_the_operator():
    """The instruction of 2026-11-18, 00:16 CST (PROJECT.md D58), item 3: "Give the actor the permitted public
    records, task requirements and accurate interface documentation." "Both existing camera views may be available
    through the supported interfaces; the actor may decide whether either or both are useful." The notes are the
    operator's sentences about the interfaces as they are: what a call takes and what it reads. They name no thing of
    a scene, no run, no cause, no value and no remedy, and they ask for nothing."""
    raw = _told(revision=True, limit_notes=NOTES, interface_notes=FACTS, interface_gaps=True)
    plain = _told(revision=True)

    assert "About the interfaces as they are:" in raw and all(f"- {text}" in raw for text in FACTS)
    assert raw.index("About these limits:") < raw.index("About the interfaces as they are:") < raw.index("Work with the interfaces as the guides describe them.")
    assert "About the interfaces as they are" not in plain
    assert _told(revision=True, interface_notes=()) == plain
    # Told alone, they stand after the limits and before the section on the monitor; a first session can be told too.
    alone = _told(interface_notes=FACTS)
    assert alone.index("The limits of an episode") < alone.index("About the interfaces as they are:") < alone.index("## The monitor and the end of an episode")
    assert "About these limits" not in alone and "Missing interface" not in alone
    with pytest.raises(ValueError, match="a note on the interfaces is a sentence"):
        _told(interface_notes=("  ",))


REFERENCE = {
    "file": "reference/library-excerpts.md",
    "what": "excerpts of a public skill library of another project: candidates from a scene, their ranking and a filter by the solver",
    "source": "Another Project, public page https://example.org/skills (retrieved 2026-11-19)",
}


def test_a_session_can_be_told_of_reference_material_from_outside_the_project_with_its_source():
    """The instruction of 2026-11-19 (PROJECT.md D59), item 2: "Give the actor the relevant excerpts as reference
    material and record this external assistance. Let it determine how to adapt them using available observations
    and execution evidence. Do not provide scene-specific destination coordinates or prescribe the repair." The
    section names the file, what it is and where it is from; it says that it is no requirement and that whether
    and how it is adapted is the session's; it asks for the adaptation to be told with its source."""
    raw = _told(revision=True, references=(REFERENCE,))
    flat = " ".join(raw.split())
    plain = _told(revision=True)

    for words in (
        "## Reference material from outside this project",
        "`reference/library-excerpts.md`: excerpts of a public skill library of another project",
        "Source: Another Project, public page https://example.org/skills (retrieved 2026-11-19).",
        "It is not a requirement",
        "its numbers, its names and its constants are its own",
        "Whether and how any of it is adapted",
        "under the heading **Adapted from the reference**",
        "says so in a comment",
    ):
        assert words in flat, words
    assert "Reference material" not in plain and _told(revision=True, references=()) == plain
    assert raw.index("## Reference material from outside this project") < raw.index("## The monitor and the end of an episode")
    for bad in ({"file": "../x.md", "what": "w", "source": "s"}, {"file": "reference/x.md", "what": "", "source": "s"}, {"file": "reference/x.md", "what": "w"}):
        with pytest.raises(ValueError, match="reference"):
            _told(references=(bad,))


def test_the_users_sentences_on_a_round_may_name_things_as_the_tasks_do_and_the_text_then_says_so():
    """Framework 0.18.0. The user's sentences of 2026-11-19 on what the round is for name a thing of the tasks
    ("An area without a detected bottle is not automatically an observed, empty support surface"). The line under
    the quoted sentences said that nothing in them names a thing in a scene; where a sentence does, the line says
    what is true instead: a thing is named as the tasks name it, and no place and no remedy is named."""
    words = ("An area without a detected bottle is not automatically an observed, empty support surface.",)
    named = " ".join(_told(revision=True, round_focus=words, focus_names_things=True).split())
    plain = " ".join(_told(revision=True, round_focus=("Keep what works.",)).split())

    assert "> An area without a detected bottle" in _told(revision=True, round_focus=words, focus_names_things=True)
    assert "Where a sentence names a thing, it names it as the tasks do; nothing here names a place in a scene or a remedy." in named
    assert "of each task. Nothing here names a thing in a scene, a place or a remedy." not in named
    assert "of each task. Nothing here names a thing in a scene, a place or a remedy." in plain
    with pytest.raises(ValueError, match="sentences"):
        _told(focus_names_things=True)


EXTRA = {
    "file": "evidence/frames/0031-step-0.md",
    "what": "the frame of the scene camera at control step 0 of episode 0031, put into the robot's frame with the public tools: per cell the highest point",
}


def test_a_session_can_be_told_of_further_evidence_the_operator_made_from_public_records():
    """Framework 0.18.0 (the instruction of 2026-11-19, PROJECT.md D59, item 3: "Audit the public inputs first"). What an
    audit of the public inputs produced from recorded public observations can be handed as evidence: each file
    is named with what it is, under what the session is given; it restates public observations and nothing else."""
    raw = " ".join(_told(revision=True, extra_evidence=(EXTRA,)).split())

    assert "`evidence/frames/0031-step-0.md`: the frame of the scene camera at control step 0 of episode 0031" in raw
    assert "made by the operator from the public records with the public tools; they restate public observations" in raw
    assert "evidence/frames" not in _told(revision=True)
    for bad in ({"file": "frames/x.md", "what": "w"}, {"file": "evidence/../x.md", "what": "w"}, {"file": "evidence/x.md", "what": " "}):
        with pytest.raises(ValueError, match="evidence"):
            _told(extra_evidence=(bad,))


def test_a_session_can_be_told_of_the_table_of_the_executions_of_a_skill():
    raw = " ".join(_told(revision=True, executed=("raise_arm",)).split())

    assert "`evidence/digest/executed-raise_arm.csv`: every execution of the skill `raise_arm` in these episodes, one line each" in raw
    assert "executed-" not in _told(revision=True)


def test_the_guide_says_how_a_task_takes_a_shared_skill_and_what_a_task_may_not_do():
    flat = " ".join(shared_round.shared_guide(("arm.py", "checks.py")).split())

    for words in (
        "## 12. A skill package shared by several tasks",
        '{"shared": "<name>"}',
        '"needed_by"',
        "Every function such an entry names has to be a function of the package",
        "may not define a function under the name of a function of the package",
        "rows `call_origin`",
        "`arm.py`, `checks.py`",
    ):
        assert words in flat, words
    lowered = flat.lower()
    assert not [word for word in (*OPERATOR_WORDS, *ROUND_5_WORDS, *ROUND_6_WORDS) if word in lowered]


# ------------------------------------------------------------------------------ the workspace
def _parts(tmp_path):
    """The files each task's part of `out` starts with: the example without what the package holds, twice."""
    seeds = tmp_path / "seeds"
    seeds.mkdir(parents=True, exist_ok=True)
    (seeds / "program.py").write_text(OWN)
    (seeds / "skill_model.json").write_text(json.dumps(skill_model.example_model()))
    (seeds / "monitor.py").write_text(MONITOR)
    (seeds / "monitor_spec.json").write_text(json.dumps(valid_spec().to_mapping()))
    return {name: seeds / name for name in ("program.py", "skill_model.json", "monitor.py", "monitor_spec.json")}


def _prepared(stage: Stage, tmp_path, session: str = "0005", **options):
    seeds = _parts(tmp_path / session)
    previous = stage.where.host_only / "dev" / "0002" / "actor_out"
    fields = dict(
        session=session,
        tasks=(
            shared_round.SharedTask(name="press", language="Do the first task", plan="drawer-collection", episodes={"0031": (stage.record, PROGRAM)}, previous_out=previous, seed=seeds, digest_only={"0033": stage.record}),
            shared_round.SharedTask(name="lift", language="Do the second task", plan="drawer-collection", episodes={"0002": (stage.record, PROGRAM)}, previous_out=previous, own=True, seed=seeds),
        ),
        package="arm-1",
        package_origin=ORIGIN,
        api_text="# Public tools of a program\n",
        tool_names=TOOLS,
        limits=LIMITS,
        feature_limits=FEATURES,
        search_bounds=Bounds(),
        requirements=WORDS,
        limit_changes=CHANGES,
        check_key=KEY,
    )
    fields.update(options)
    return shared_round.prepare_shared_workspace(stage.where, **fields)


def test_the_workspace_holds_the_package_to_read_one_to_change_and_a_part_for_each_task(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)

    handed = _prepared(stage, tmp_path)

    work = handed.workspace
    assert (work / "package" / "arm.py").read_text() == ARM == (work / "out" / "package" / "arm.py").read_text()
    assert (work / "out" / "package" / "README.md").read_text() == README
    # The manifest a session edits names its files and no digest: the host computes those.
    assert json.loads((work / "out" / "package" / "package.json").read_text()) == {"schema": 1, "name": "arm", "files": ["arm.py"]}
    for task in ("press", "lift"):
        assert sorted(path.name for path in (work / "out" / "tasks" / task).iterdir()) == ["monitor.py", "monitor_spec.json", "program.py", "skill_model.json"]
        assert (work / "out" / "tasks" / task / "program.py").read_text() == OWN
        assert (work / "tasks" / task / "previous" / "program.py").is_file()
    assert (work / "tasks" / "press" / "episodes" / "0031" / "README.md").is_file() and (work / "tasks" / "lift" / "episodes" / "0002" / "README.md").is_file()
    assert not (work / "tasks" / "press" / "episodes" / "0033").exists()  # handed as compact evidence alone
    assert sorted(path.name for path in (work / "evidence" / "digest").iterdir()) == ["0002.json", "0031.json", "0033.json", "index.md"]
    for name in ("task.md", "api.md", "skill_guide.md", "monitor_guide.md"):
        assert (work / name).is_file()
    assert "## 12. A skill package shared by several tasks" in (work / "skill_guide.md").read_text()
    assert "## 11. Your own account" in (work / "skill_guide.md").read_text()
    manifest = handed.manifest
    assert manifest["scope"] == "shared_package_revision" and manifest["shared"]["sessions"] == {"press": "0005p", "lift": "0005l"}
    assert manifest["learning_records"] == list(shared_round.SHARED_RECORDS) and manifest["account_required"] is True
    assert manifest["package"]["label"] == "arm-1" and manifest["exported"]["0033"]["digest_only"] is True
    assert manifest["out_seeded"]["package"] == ["README.md", "arm.py", "package.json"]
    # What only the host has is in no file of the workspace.
    everything = "".join(path.read_text(errors="replace") for path in work.rglob("*") if path.is_file() and path.suffix != ".png")
    assert "a_joint_only_the_host_names" not in everything and "task_success" not in everything and str(stage.where.host_only) not in everything
    with pytest.raises(FileExistsError):  # a session is prepared once
        _prepared(stage, tmp_path / "again")


@pytest.mark.parametrize(
    ("change", "said"),
    [
        (lambda tasks: tasks[:1], "at least two tasks"),
        (lambda tasks: (tasks[0], dataclasses.replace(tasks[1], name="press")), "name of its own"),
        (lambda tasks: (tasks[0], dataclasses.replace(tasks[1], name="Lift")), "name of its own"),
        (lambda tasks: (tasks[0], dataclasses.replace(tasks[1], episodes={"0031": tasks[1].episodes["0002"]})), "one name in the workspace"),
    ],
)
def test_a_scope_that_cannot_be_prepared_leaves_no_workspace(tmp_path, change, said):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    seeds = _parts(tmp_path)
    tasks = (
        shared_round.SharedTask(name="press", language="a", plan="drawer-collection", episodes={"0031": (stage.record, PROGRAM)}, seed=seeds),
        shared_round.SharedTask(name="lift", language="b", plan="drawer-collection", episodes={"0002": (stage.record, PROGRAM)}, seed=seeds),
    )

    with pytest.raises(ValueError, match=said):
        _prepared(stage, tmp_path / "x", tasks=change(tasks))

    assert not (stage.where.workspaces / "dev-0005-actor").exists()


# ---------------------------------------------------------------------------------- the split
def _shared_entry() -> dict:
    return next(copy.deepcopy(skill) for skill in skill_model.example_model()["skills"] if skill["name"] == "raise_arm")


def _declaration() -> dict:
    """The declaration of a task that takes the skill of the package and keeps its own."""
    model = skill_model.example_model()
    model["skills"] = [skill if skill["name"] != "raise_arm" else {"shared": "raise_arm", "needed_by": {"angle": ["press.raised"]}} for skill in model["skills"]]
    model["conclude"] = "conclude"
    return model


CONCLUDE = '\n\ndef conclude(facts, history, end):\n    return {"task": "unknown", "requirements": [], "revision_request": None, "evidence": ""}\n'


def _handed_over(stage: Stage, tmp_path, session: str = "0005", *, entries=None, program: str = OWN + CONCLUDE, **options):
    """The session revised the package (a comment and an entry) and handed over a part for each task; the host took it."""
    out = _prepared(stage, tmp_path, session, **options).workspace / "out"
    (out / "package" / "arm.py").write_text(ARM + "\n\ndef settle_time():\n    return 3\n")
    if entries is not False:
        (out / "package" / "skill_model.json").write_text(json.dumps({"schema": 1, "skills": [_shared_entry()] if entries is None else entries}))
    for task in ("press", "lift"):
        (out / "tasks" / task / "program.py").write_text(program)
        (out / "tasks" / task / "skill_model.json").write_text(json.dumps(_declaration()))
    (out / "assumptions.md").write_text("## 1\n**What is assumed** ...\n")
    take_output(stage.where, session)


def test_the_hand_over_is_split_into_one_registered_package_and_a_session_for_each_task(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _handed_over(stage, tmp_path)

    told = shared_round.split_hand_over(stage.where, "0005", label="shared-1", by="Agent B (operator)", note="the first hand-over")

    assert told["entry"] == "shared_hand_over_split" and told["sessions"] == {"press": "0005p", "lift": "0005l"} and told["shared_skills"] == ["raise_arm"]
    package = told["package"]
    registered = stage.where.host_only / "dev" / "packages" / "shared-1"
    assert package["label"] == "shared-1" and package["shared"] is True and package["from_session"] == "0005"
    assert package["manifest_sha256"] == hashlib.sha256((registered / "package.json").read_bytes()).hexdigest()
    assert package["model_entries_sha256"] == hashlib.sha256((registered / "skill_model.json").read_bytes()).hexdigest()
    # What became of the package the session was given: every function kept, one added.
    against = told["against_the_package_it_was_given"]
    assert against["new"] == ["settle_time"] and against["changed"] == [] and against["removed"] == [] and len(against["identical"]) == 5
    plans = {}
    for task, own in told["sessions"].items():
        directory = stage.where.host_only / "dev" / own
        manifest = json.loads((directory / "handover.json").read_text())
        assert manifest["parent_session"] == "0005" and manifest["task"] == task and manifest["package"] == package
        assert sorted(path.name for path in (directory / "actor_out").iterdir()) == ["monitor.py", "monitor_spec.json", "program.py", "skill_model.json"]
        plan = revision_plan(stage.where, session=own, name=f"{task}-dev-1", seed_plan=_seed_plan(stage), bounds=Bounds())
        # What runs: the registered package, then this task's program; and the declaration with the entry of the package.
        source = plan.program.read_text()
        assert plan.program == program_of_session(stage.where, own) and skill_package.is_assembled(source) and "def settle_time" in source
        assert plan.skill_model == declaration_of_session(stage.where, own) == directory / "assembled" / "skill_model.json"
        ran = json.loads(plan.skill_model.read_text())
        entry = _shared_entry()
        assert [skill["name"] for skill in ran["skills"]] == ["press", "raise_arm"] and ran["skills"][1] == entry
        assert development.hand_over_refusals(plan, TOOLS) == [] and shared_refusals(stage.where, own) == []
        assert json.loads((directory / "assembled" / "declaration_record.json").read_text())["shared"] == ["raise_arm"]
        plans[task] = plan
    # Both tasks run one source and one declaration here, because the two parts of this test are the same.
    assert plans["press"].program_sha256 == plans["lift"].program_sha256 and plans["press"].skill_model_sha256 == plans["lift"].skill_model_sha256
    with pytest.raises(FileExistsError, match="split once"):
        shared_round.split_hand_over(stage.where, "0005", label="shared-2", by="b", note="n")


def test_a_shared_skill_that_declares_a_pool_keeps_it_through_the_split_and_into_what_runs(tmp_path):
    """Framework 0.18.0: the entry of a shared skill is written into the declaration of every task as it is, the
    pool with it; the check before an episode accepts it and the composed program of each task says it."""
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _handed_over(stage, tmp_path, entries=[{**_shared_entry(), "pool": True}])

    told = shared_round.split_hand_over(stage.where, "0005", label="shared-1", by="Agent A (operator)", note="a hand-over with a pool")

    assert told["entry"] == "shared_hand_over_split"
    for own in told["sessions"].values():
        plan = revision_plan(stage.where, session=own, name="dev-1", seed_plan=_seed_plan(stage), bounds=Bounds())
        ran = json.loads(plan.skill_model.read_text())
        assert next(skill for skill in ran["skills"] if skill["name"] == "raise_arm")["pool"] is True
        assert development.hand_over_refusals(plan, TOOLS) == [] and shared_refusals(stage.where, own) == []
        composed = skill_model.compose(plan.program.read_text(), plan.skill_model.read_text(), ordering="neutral", bounds=Bounds())
        assert composed.count("'pool': True") == 1 and "'name': 'raise_arm', 'pool': True" in composed


def test_a_bundle_frozen_from_a_part_names_the_package_by_both_digests(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _handed_over(stage, tmp_path)
    told = shared_round.split_hand_over(stage.where, "0005", label="shared-1", by="b", note="n")
    plan = revision_plan(stage.where, session="0005p", name="drawer-dev-0021", seed_plan=_seed_plan(stage), bounds=Bounds())
    _episode_on_record(stage, plan)

    frozen = development.freeze_bundle(stage.where, session="0005p", episode="drawer-dev-0021", by="b", note="n", label="round-9-press", bundle_hash_of=lambda other: "c" * 64)

    assert frozen["skill_model_sha256"] == plan.skill_model_sha256 == hashlib.sha256(plan.skill_model.read_bytes()).hexdigest()
    assert frozen["package"] == {key: told["package"][key] for key in ("label", "name", "manifest_sha256", "model_entries_sha256", "shared")}


@pytest.mark.parametrize(
    ("options", "said"),
    [
        ({"entries": False}, "the package shares no skill"),
        ({"entries": [dict(_shared_entry(), execute="press_execute")]}, "the shared skill `raise_arm` names `press_execute`, which the package does not define"),
        ({"entries": [_shared_entry(), _shared_entry()]}, "a shared skill is entered once"),
    ],
)
def test_a_package_that_cannot_be_the_shared_one_is_not_registered_and_nothing_is_split(tmp_path, options, said):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _handed_over(stage, tmp_path, **options)

    told = shared_round.split_hand_over(stage.where, "0005", label="shared-1", by="b", note="n")

    assert told["entry"] == "shared_hand_over_refused" and any(said in text for text in told["refusals"]), told["refusals"]
    assert not (stage.where.host_only / "dev" / "packages" / "shared-1").exists() and not (stage.where.host_only / "dev" / "0005p").exists()
    assert not (stage.where.host_only / "dev" / "0005" / "split.json").exists()  # a later hand-over is another session


def test_a_part_that_is_missing_a_file_is_told_and_a_session_of_another_scope_is_not_split(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    out = _prepared(stage, tmp_path).workspace / "out"
    (out / "package" / "skill_model.json").write_text(json.dumps({"skills": [_shared_entry()]}))
    (out / "tasks" / "lift" / "monitor.py").unlink()
    take_output(stage.where, "0005")

    told = shared_round.split_hand_over(stage.where, "0005", label="shared-1", by="b", note="n")

    assert told["refusals"] == ["out/tasks/lift/monitor.py is missing"]
    with pytest.raises(ValueError, match="not prepared to revise a shared package"):
        shared_round.split_hand_over(stage.where, "0002", label="shared-1", by="b", note="n")


def test_a_part_may_not_replace_a_function_of_the_shared_package_or_define_a_skill_under_a_shared_name(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    again = OWN + CONCLUDE + "\n\ndef turn(index, by):\n    return {'status': 'done', 'evidence': 'its own'}\n\n\nRAISED = 0.08\nimport math\nOWN_LIMIT = 3\n"
    _handed_over(stage, tmp_path, program=again)
    shared_round.split_hand_over(stage.where, "0005", label="shared-1", by="b", note="n")

    refused = shared_refusals(stage.where, "0005p")

    assert len(refused) == 2 and "`turn`: the shared package defines a function of this name" in refused[0]
    assert "may not replace a function of the shared package" in refused[0]
    # A constant of the package bound again by the task is a second version of what is shared; a name of its own and an import are not.
    assert "`RAISED`: the shared package binds this name at its top level" in refused[1] and "OWN_LIMIT" not in refused[1] and "math" not in refused[1]
    # A session of another scope may still replace a function of its package, as before.
    assert shared_refusals(stage.where, "0002") == []
    # A skill of the task under the name of a shared one: the declaration that runs cannot be made.
    kept = stage.where.host_only / "dev" / "0005l" / "actor_out" / "skill_model.json"
    kept.write_text(json.dumps(skill_model.example_model()))
    with pytest.raises(ValueError, match="raise_arm: the package shares a skill of this name"):
        declaration_of_session(stage.where, "0005l")


def test_a_later_session_starts_from_what_the_actor_handed_over_and_is_shown_all_of_it(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _handed_over(stage, tmp_path)
    kept = stage.where.host_only / "dev" / "0005" / "actor_out"

    handed = _prepared(stage, tmp_path, "0006", previous_out=kept)

    work = handed.workspace
    assert "def settle_time" in (work / "out" / "package" / "arm.py").read_text()  # its package, not the registered one
    assert (work / "package" / "arm.py").read_text() == ARM  # the registered one is still there to read
    assert json.loads((work / "out" / "package" / "skill_model.json").read_text())["skills"][0]["name"] == "raise_arm"
    assert json.loads((work / "out" / "tasks" / "press" / "skill_model.json").read_text()) == _declaration()
    assert (work / "previous" / "assumptions.md").is_file() and (work / "previous" / "tasks" / "lift" / "program.py").is_file()
    assert handed.manifest["shared"]["revision"] is True and handed.manifest["shared"]["sessions"] == {"press": "0006p", "lift": "0006l"}
    assert "has since been run, unchanged" in " ".join((work / "task.md").read_text().split()) and not (work / "refusals.md").exists()
    # After a refused hand-over the texts of the check go back to its writer, and only to a session that is given that hand-over.
    refused = _prepared(stage, tmp_path, "0007", previous_out=kept, refusals=("program.py: `turn`: the shared package defines a function of this name.",))
    assert "- program.py: `turn`: the shared package defines" in (refused.workspace / "refusals.md").read_text()
    assert "none of it has run" in " ".join((refused.workspace / "task.md").read_text().split()) and refused.manifest["refusals_told"]
    with pytest.raises(ValueError, match="it is given that hand-over"):
        _prepared(stage, tmp_path, "0008", refusals=("x",))
    # A package that cannot be read as one goes back to its writer as it is, every file of it.
    (kept / "package" / "package.json").write_text("{not json")
    (kept / "package" / "notes.txt").write_text("a file the manifest does not list")
    again = _prepared(stage, tmp_path, "0009", previous_out=kept, refusals=("package.json is not JSON",))
    assert (again.workspace / "out" / "package" / "package.json").read_text() == "{not json"
    assert (again.workspace / "out" / "package" / "notes.txt").is_file() and "def settle_time" in (again.workspace / "out" / "package" / "arm.py").read_text()


def test_what_a_round_is_for_is_written_into_the_task_and_kept_in_the_hosts_record_of_what_was_handed(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _handed_over(stage, tmp_path)
    kept = stage.where.host_only / "dev" / "0005" / "actor_out"

    handed = _prepared(stage, tmp_path, "0006", previous_out=kept, round_focus=FOCUS, read_against_requirements=True)

    told = (handed.workspace / "task.md").read_text()
    assert all(f"> {text}" in told for text in FOCUS) and "what the user requires as well" in " ".join(told.split())
    assert handed.manifest["round_focus"] == [{"text": text, "source": "user"} for text in FOCUS]
    assert handed.manifest["read_against_requirements"] is True
    plain = _prepared(stage, tmp_path, "0007", previous_out=kept)
    assert plain.manifest["round_focus"] == [] and plain.manifest["read_against_requirements"] is False
    with pytest.raises(ValueError, match="runs of its own hand-over"):
        _prepared(stage, tmp_path, "0008", read_against_requirements=True)
    assert not (stage.where.workspaces / "dev-0008-actor").exists()  # refused before anything is written


def test_the_notes_on_the_limits_are_written_into_the_task_and_kept_in_the_hosts_record_of_what_was_handed(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _handed_over(stage, tmp_path)
    kept = stage.where.host_only / "dev" / "0005" / "actor_out"

    handed = _prepared(stage, tmp_path, "0006", previous_out=kept, limit_notes=NOTES, interface_gaps=True)

    told = (handed.workspace / "task.md").read_text()
    assert all(f"- {text}" in told for text in NOTES) and "**Missing interface**" in told
    assert handed.manifest["limit_notes"] == [{"text": text, "source": "operator"} for text in NOTES]
    assert handed.manifest["interface_gaps"] is True
    plain = _prepared(stage, tmp_path, "0007", previous_out=kept)
    assert plain.manifest["limit_notes"] == [] and plain.manifest["interface_gaps"] is False
    assert "About these limits" not in (plain.workspace / "task.md").read_text()


def test_the_notes_on_the_interfaces_are_written_into_the_task_and_kept_in_the_hosts_record_of_what_was_handed(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _handed_over(stage, tmp_path)
    kept = stage.where.host_only / "dev" / "0005" / "actor_out"

    handed = _prepared(stage, tmp_path, "0006", previous_out=kept, interface_notes=FACTS)

    told = (handed.workspace / "task.md").read_text()
    assert "About the interfaces as they are:" in told and all(f"- {text}" in told for text in FACTS)
    assert handed.manifest["interface_notes"] == [{"text": text, "source": "operator"} for text in FACTS]
    plain = _prepared(stage, tmp_path, "0007", previous_out=kept)
    assert plain.manifest["interface_notes"] == [] and "About the interfaces as they are" not in (plain.workspace / "task.md").read_text()


def test_reference_material_is_written_into_the_workspace_and_kept_in_the_hosts_record_of_what_was_handed(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _handed_over(stage, tmp_path)
    kept = stage.where.host_only / "dev" / "0005" / "actor_out"
    source = tmp_path / "excerpts.md"
    source.write_text("# Excerpts\n\nA candidate is kept when the solver answers for it.\n")

    frame = tmp_path / "frame.md"
    frame.write_text("| x | y | top |\n")

    handed = _prepared(
        stage, tmp_path, "0006", previous_out=kept, references=({**REFERENCE, "path": source},), candidate_pools=True, executed=("raise_arm",),
        extra_evidence=({**EXTRA, "path": frame},),
    )

    work = handed.workspace
    assert (work / "reference" / "library-excerpts.md").read_text() == source.read_text()
    assert "## Reference material from outside this project" in (work / "task.md").read_text()
    assert handed.manifest["references"] == [
        {**REFERENCE, "sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "bytes": source.stat().st_size, "given_by": "operator"}
    ]
    # The section of the guide on a pool comes after the one on a shared package, and the record says it was told.
    guide = (work / "skill_guide.md").read_text()
    assert guide.index("## 12. A skill package shared by several tasks") < guide.index("## 13. A pool of candidates (optional)")
    assert handed.manifest["candidate_pools"] is True and handed.manifest["executed"] == ["raise_arm"]
    assert (work / "evidence" / "digest" / "executed-raise_arm.csv").is_file()
    assert (work / "evidence" / "frames" / "0031-step-0.md").read_text() == frame.read_text()
    assert handed.manifest["extra_evidence"] == [
        {**EXTRA, "sha256": hashlib.sha256(frame.read_bytes()).hexdigest(), "bytes": frame.stat().st_size, "made_by": "operator", "from": "public records"}
    ]
    plain = _prepared(stage, tmp_path, "0007", previous_out=kept)
    assert plain.manifest["references"] == [] and plain.manifest["candidate_pools"] is False and plain.manifest["executed"] == []
    assert plain.manifest["extra_evidence"] == [] and not (plain.workspace / "evidence" / "frames").exists()
    assert not (plain.workspace / "reference").exists() and "## 13." not in (plain.workspace / "skill_guide.md").read_text()
    assert not list((plain.workspace / "evidence" / "digest").glob("executed-*"))
    assert plain.manifest["validated_motion"] is None and "## 14." not in (plain.workspace / "skill_guide.md").read_text()


def test_a_session_of_a_round_with_validated_motion_is_told_of_the_interface_and_the_record_says_so(tmp_path):
    """Framework 0.19.0 (PROJECT.md D60): the section of the guide on validated motion is handed when the round runs
    under search policy 2 with the planner that checks collisions, and the host's record names the policy."""
    from friday_agent.isolation.planner import SearchPolicy

    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _handed_over(stage, tmp_path)
    kept = stage.where.host_only / "dev" / "0005" / "actor_out"

    handed = _prepared(stage, tmp_path, "0006", previous_out=kept, candidate_pools=True, validated_motion=SearchPolicy(version=2, max_validations=12))

    guide = (handed.workspace / "skill_guide.md").read_text()
    assert guide.index("## 13. A pool of candidates (optional)") < guide.index("## 14. Validated motion (optional)")
    assert "at most 12 validations" in " ".join(guide.split())
    assert handed.manifest["validated_motion"] == {"version": 2, "max_validations": 12}


def test_a_session_without_a_shared_skill_runs_its_declaration_as_it_handed_it_over(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)

    assert declaration_of_session(stage.where, "0002") == stage.where.host_only / "dev" / "0002" / "actor_out" / "skill_model.json"
    assert declaration_of_session(stage.where, "0009") is None  # nothing was handed over
