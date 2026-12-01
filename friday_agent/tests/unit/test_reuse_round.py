"""Review, curation and reuse: what a reviewer and a fresh actor are handed, the registered package, and what runs.

The hand-over of these tests is the example of the guide (three joints of an arm). Nothing here is a robot task.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat

import pytest

from friday_agent import development, reuse_round, skill_model, skill_package, skill_round
from friday_agent.broker import ProcessLimits
from friday_agent.development import prepare_review, program_of_session, register_package, revision_plan, run_review, take_output
from friday_agent.isolation.planner import Bounds
from friday_agent.libero_episode import HOST_ONLY_KEYS, plans
from friday_agent.run import run_episode
from support import Rig, valid_spec
from test_development import CAMPAIGN, INIT, LANGUAGE, LIMITS, RESULT, Stage, _episode_on_record, _seed_plan, _write
from test_skill_round import OPERATOR_WORDS, REQUIREMENT, ROUND_5_WORDS, ROUND_6_WORDS, _handed_over
import test_replay

TOOLS = ("get_robot_state", "move_to_joints")
# The example of the guide cut in two: what a review selected of it, and what a fresh actor writes around it.
_CHUNKS = skill_model.EXAMPLE_PROGRAM.strip("\n").split("\n\n\n")
_SELECTED = ("joints", "turn", "raise_candidates", "raise_predict", "raise_execute")


def _name(chunk: str) -> str:
    return chunk.split("(")[0].replace("def ", "") if chunk.startswith("def ") else ""


ARM = "\n\n\n".join(chunk for chunk in _CHUNKS if not chunk.startswith("def ") or _name(chunk) in _SELECTED) + "\n"
OWN = "\n\n\n".join(chunk for chunk in _CHUNKS if chunk.startswith("def ") and _name(chunk) not in _SELECTED) + "\n"
README = "# The arm package\n\n`turn(index, by)` turns one joint; `raise_*` are the functions of the skill that raises the arm.\n"


def _package_source(tmp_path, *, arm: str = ARM, manifest: dict | None = None):
    directory = tmp_path / "selected"
    directory.mkdir(parents=True)
    (directory / "arm.py").write_text(arm)
    (directory / "README.md").write_text(README)
    (directory / "package.json").write_text(json.dumps(manifest if manifest is not None else {"name": "arm", "from_session": "0002", "files": ["arm.py"]}))
    return directory


def _registered(stage: Stage, tmp_path, label: str = "arm-1"):
    """Session 0002 handed over the example skill model; a package selected from it is registered."""
    _handed_over(stage)
    return register_package(stage.where, label, _package_source(tmp_path), from_session="0002", by="Agent B (operator)", note="the review of this test")


def _fresh(stage: Stage, session: str = "0003", **options):
    fields = dict(
        session=session,
        monitor_required=True,
        skill_model=True,
        search_bounds=Bounds(),
        tool_names=TOOLS,
        requirements=(REQUIREMENT,),
        package="arm-1",
        reuse=True,
    )
    fields.update(options)
    return stage.prepare(**fields)


def _reused(stage: Stage, session: str = "0003", *, program: str = OWN):
    """The fresh actor of ``session`` handed over its own functions, the declaration and a monitor; the host took them."""
    out = _fresh(stage, session).workspace / "out"
    (out / "program.py").write_text(program)
    (out / "skill_model.json").write_text(json.dumps(skill_model.example_model()))
    (out / "monitor.py").write_text("def monitor(a, b, c, d):\n    return {}\n")
    (out / "monitor_spec.json").write_text(json.dumps(valid_spec().to_mapping()))
    (out / "reuse.md").write_text("## Reused as it is\n- turn\n")
    take_output(stage.where, session)


# ----------------------------------------------------------------------------- the texts
def test_a_review_is_asked_the_users_four_checks_and_decides_nothing():
    text = reuse_round.review_text(language="Do the task", session="0008", episodes=("0009", "0010"), curate=False, guides=("skill_guide.md", "monitor_guide.md"))
    flat = " ".join(text.split())

    assert reuse_round.REVIEW_CHECKS == (
        "consistency between skill conditions, predicted effects, object bindings, and monitors",
        "which claims have execution evidence and which remain hypotheses",
        "whether a lesson should update an existing entry or become a new one",
        "what execution would test the proposed change",
    )
    for check in reuse_round.REVIEW_CHECKS:  # the user's words, as they were given
        assert check[1:] in flat, check
    for words in (
        "You did not write any of it",
        "You run nothing",
        "nothing you write changes what was handed over or what ran",
        "Experiments decide whether a revision works",
        "You decide nothing about which runs are made",
        "You are not told whether an episode counts as a success",
        "`evidence/index.md`: the 2 episodes at a glance",
        "session 0008",
        "`skill_guide.md`",
    ):
        assert words in flat, words
    for name in reuse_round.REVIEW_FILES:
        assert f"`{name}`" in text
    assert "package/" not in text and "`api.md`" not in text  # asked for only with a curation; named only when it is there
    lowered = text.lower()
    assert not [word for word in (*OPERATOR_WORDS, *ROUND_5_WORDS, *ROUND_6_WORDS) if word in lowered]


def test_a_curation_asks_for_the_code_as_it_is_without_the_whole_task_and_its_history():
    text = reuse_round.review_text(language="Do the task", session="0008", episodes=("0009",), curate=True)
    flat = " ".join(text.split())

    for words in (
        "`package/`: a selection of what could be used again",
        '"from_session": "0008"',
        '"select": ["<function>", ...]',
        "**You write no code.** The host copies each function you name as it is",
        "with every function it reaches and every constant and piece of state it reads",
        "Do not select what belongs to this task as a whole",
        "nor a function you would change: name that one in `review.md`",
        "No account of how this task was solved and no history of what went wrong on the way",
        "no tool is called while a file is loaded",
        "one that reaches most of the program is not a selection",
    ):
        assert words in flat, words
    lowered = text.lower()
    assert not [word for word in (*OPERATOR_WORDS, *ROUND_5_WORDS, *ROUND_6_WORDS) if word in lowered]


def _reuse_task(**options) -> str:
    fields = dict(language="Do the other task", episodes=("0001",), limits=LIMITS, package_files=("arm.py", "checks.py"), requirements=(REQUIREMENT,))
    fields.update(options)
    return reuse_round.reuse_text(**fields)


def test_a_fresh_actor_is_told_how_the_package_runs_and_what_to_record_of_it_and_nothing_of_how_to_do_the_task():
    text = _reuse_task()
    flat = " ".join(text.split())

    for words in (
        'It is told: "Do the other task".',
        "You have not worked on this task before",
        "will be run, unchanged, from several starts of this task, among them starts that are in none of the records",
        "During an episode nothing calls you or any other model",
        "The code is in `package/arm.py`, `package/checks.py`; you may read it",
        "You are not given the program of that other task, nor how it came about",
        "the files of the package are loaded first, in the order given above, and your `program.py` after them, as one source",
        "you do not copy what you reuse, you call it",
        "under the name of a function of the package replaces it",
        "what runs is the package as it was registered",
        "Nothing here says which",
        f"> {REQUIREMENT}",
        "You are not told whether an episode counts as a success",
    ):
        assert words in flat, words
    for heading in reuse_round.REUSE_HEADINGS:
        assert f"**{heading}**" in text
    assert reuse_round.REUSE_HEADINGS == ("Reused as it is", "Parameterized", "Added", "Rewritten")
    for name in ("program.py", "skill_model.json", "monitor.py", "monitor_spec.json", *reuse_round.REUSE_RECORDS):
        assert f"`{name}`" in text
    # A fresh actor has no last hand-over: nothing speaks of one, and nothing asks it to diagnose or change one.
    for absent in ("previous/", "diagnosis.md", "changes.md", "evidence/digest", "section 11"):
        assert absent not in text, absent
    lowered = text.lower()
    assert not [word for word in (*OPERATOR_WORDS, *ROUND_5_WORDS, *ROUND_6_WORDS) if word in lowered]
    more = _reuse_task(digest=True, account=True, feedback=("Episode 0001: at its end the task was not completed.",))
    assert "`evidence/digest/index.md`" in more and "section 11" in more and "`feedback.md`" in more


def test_a_later_session_is_told_of_its_package_and_of_the_compact_evidence_after_the_task_of_its_scope():
    note, digest = reuse_round.package_note(("arm.py",)), reuse_round.digest_note()

    assert note.startswith("## The skill package") and "`package/arm.py`" in note and "you do not copy what you reuse, you call it" in " ".join(note.split())
    assert "the package first, your `program.py` after the last line that starts with `# ---- Friday:`" in " ".join(note.split())
    assert skill_package.MARK_PACKAGE.startswith("# ---- Friday:") and skill_package.MARK_PROGRAM.startswith("# ---- Friday:")
    assert "`evidence/digest/index.md`" in digest and "the detail is in `episodes/`" in digest
    lowered = (note + digest).lower()
    assert not [word for word in (*OPERATOR_WORDS, *ROUND_5_WORDS, *ROUND_6_WORDS) if word in lowered]


# ------------------------------------------------------------------- the registered package
def test_a_package_is_registered_once_with_every_digest_and_what_each_function_is_against_the_hand_over(tmp_path):
    stage = Stage(tmp_path)

    told = _registered(stage, tmp_path)

    kept = stage.where.host_only / "dev" / "packages" / "arm-1"
    assert sorted(path.name for path in kept.iterdir()) == ["README.md", "arm.py", "package.json", "registration.json"]
    assert (kept / "arm.py").read_text() == ARM and stat.S_IMODE(os.stat(kept / "arm.py").st_mode) == 0o600
    assert stat.S_IMODE(os.stat(kept).st_mode) == 0o700
    manifest = json.loads((kept / "package.json").read_text())
    assert manifest["from_session"] == "0002" and manifest["files"] == [
        {"path": "arm.py", "sha256": hashlib.sha256(ARM.encode()).hexdigest(), "functions": list(_SELECTED)}
    ]
    assert told["entry"] == "package_registered" and told["label"] == "arm-1" and told["name"] == "arm" and told["by"] == "Agent B (operator)"
    assert told["manifest_sha256"] == hashlib.sha256((kept / "package.json").read_bytes()).hexdigest()
    # Every function of the selection is the function of that name in the program of session 0002, as it is.
    assert told["check"]["against_source"] == {"identical": 5, "changed": 0, "new": 0, "statements_at_the_top_level": {"identical": 2, "other": 0}}
    assert json.loads((kept / "registration.json").read_text())["check"]["problems"] == []
    with pytest.raises(FileExistsError, match="already registered"):
        register_package(stage.where, "arm-1", _package_source(tmp_path / "again"), from_session="0002", by="b", note="n")


def test_a_package_with_a_problem_is_not_registered_and_a_changed_function_is_told_not_refused(tmp_path):
    stage = Stage(tmp_path)
    _handed_over(stage)

    with pytest.raises(ValueError, match="is called while the source is loaded"):
        register_package(stage.where, "p1", _package_source(tmp_path / "a", arm=ARM + "\nstart = joints()\n"), from_session="0002", by="b", note="n")
    with pytest.raises(ValueError, match="it is registered as selected from session 0002"):
        register_package(stage.where, "p1", _package_source(tmp_path / "b", manifest={"name": "arm", "from_session": "0001", "files": ["arm.py"]}), from_session="0002", by="b", note="n")
    with pytest.raises(ValueError, match="handed over no program.py"):
        register_package(stage.where, "p1", _package_source(tmp_path / "c"), from_session="0009", by="b", note="n")
    with pytest.raises(ValueError, match="says who gave it"):
        register_package(stage.where, "p1", tmp_path / "c" / "selected", from_session="0002", by="", note="n")
    with pytest.raises(ValueError, match="labelled by letters"):
        register_package(stage.where, "../p1", tmp_path / "c" / "selected", from_session="0002", by="b", note="n")
    assert not (stage.where.host_only / "dev" / "packages").exists()  # nothing was kept of what was refused
    changed = register_package(stage.where, "p1", _package_source(tmp_path / "d", arm=ARM.replace("target[index] + by", "target[index] + 2 * by")), from_session="0002", by="b", note="n")
    assert changed["check"]["against_source"]["changed"] == 1 and changed["check"]["functions"]["turn"]["against_source"] == "changed"


# ------------------------------------------------------- what a fresh actor is handed
def test_a_fresh_actor_is_handed_the_package_the_interfaces_and_the_records_of_its_task_and_nothing_of_the_other(tmp_path):
    stage = Stage(tmp_path)
    registered = _registered(stage, tmp_path)

    handed = _fresh(stage, digest=True, account=True)

    workspace = handed.workspace
    assert sorted(path.name for path in workspace.iterdir()) == [
        "api.md", "episodes", "evidence", "monitor_guide.md", "out", "package", "skill_guide.md", "task.md",
    ]
    assert sorted(path.name for path in (workspace / "package").iterdir()) == ["README.md", "arm.py", "package.json"]
    assert (workspace / "package" / "arm.py").read_text() == ARM and list((workspace / "out").iterdir()) == []
    assert not (workspace / "previous").exists()  # no last hand-over, no learning records of the other task
    assert (workspace / "task.md").read_text() == reuse_round.reuse_text(
        language=LANGUAGE, episodes=("0001",), limits=LIMITS, package_files=("arm.py",), requirements=(REQUIREMENT,), digest=True, account=True
    )
    assert (workspace / "skill_guide.md").read_text() == skill_round.skill_guide(Bounds(), account=True)
    assert "## 11. Your own account at the end of an episode (optional)" in (workspace / "skill_guide.md").read_text()
    assert sorted(path.name for path in (workspace / "evidence" / "digest").iterdir()) == ["0001.json", "index.md"]
    manifest = handed.manifest
    assert manifest["package"] == {
        "label": "arm-1", "name": "arm", "from_session": "0002", "manifest_sha256": registered["manifest_sha256"], "files": ["arm.py"],
    }
    assert manifest["reuse"] is True and manifest["learning_records"] == list(reuse_round.REUSE_RECORDS) and manifest["account_interface"] is True
    assert manifest["evidence_digest"] == ["evidence/digest/0001.json", "evidence/digest/index.md"] and manifest["previous"] is False
    texts = "\n".join(stage.texts(workspace).values())
    for word in ("task_success", "a_joint_only_the_host_names", "registration.json", str(stage.where.host_only)):
        assert word not in texts, word
    for name, text in stage.texts(workspace).items():
        for key in sorted(HOST_ONLY_KEYS - {"seed", "info", "done", "joints"}):
            assert f'"{key}"' not in text, (name, key)


def test_a_reuse_session_is_a_fresh_one_with_a_registered_package_and_no_other_scope(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    previous = stage.where.host_only / "dev" / "0002" / "actor_out"

    for change in (dict(package=None), dict(skill_model=False, search_bounds=None), dict(previous_out=previous), dict(previous_out=previous, skill_model_revision=True)):
        with pytest.raises(ValueError, match="a session that reuses a skill package is a fresh one"):
            _fresh(stage, "0004", **change)
    with pytest.raises(ValueError, match="no package is registered under arm-9"):
        _fresh(stage, "0004", package="arm-9")
    with pytest.raises(ValueError, match="is told that a monitor is required"):
        _fresh(stage, "0004", monitor_required=False)
    with pytest.raises(ValueError, match="the session has to hand one over"):
        stage.prepare(session="0004", account=True)
    assert not (stage.where.workspaces / "dev-0004-actor").exists()  # refused before anything was written
    # A later session of that actor keeps the package: the task of its scope, and a note on the package after it.
    _reused(stage)
    later = stage.prepare(
        session="0005", previous_out=stage.where.host_only / "dev" / "0003" / "actor_out", monitor_required=True, skill_model=True,
        search_bounds=Bounds(), tool_names=TOOLS, skill_model_revision=True, package="arm-1", digest=True,
    )
    task = (later.workspace / "task.md").read_text()
    assert "What this session is for" in task and task.rstrip("\n").endswith(reuse_round.digest_note().rstrip("\n"))
    assert reuse_round.package_note(("arm.py",)).rstrip("\n") in task
    # Since 0.13.1 it is also told the part of the monitor's contract that concerns completion, after the package.
    assert reuse_round.completion_note().rstrip("\n") in task
    assert task.index(reuse_round.package_note(("arm.py",)).rstrip("\n")) < task.index("## The monitor and the end of an episode")
    assert later.manifest["package"]["label"] == "arm-1" and later.manifest["reuse"] is False
    assert later.manifest["learning_records"] == list(skill_round.LEARNING_RECORDS)


def test_a_fresh_actor_is_told_that_the_monitor_judges_completion_and_declares_it():
    """Framework 0.13.1. The task of every other first session says that the monitor judges whether the task is complete
    and that the program keeps sending control steps while it looks; the task of a fresh actor with a package did not,
    and the first such actor handed over a monitor that never declares. The sentence names nothing of a scene."""
    text = " ".join(_reuse_task().split())

    assert "whether the task is complete, and it is what declares an episode complete (`declare_done`)" in text
    assert "an episode in which nothing declares ends when the program ends, with its completion not declared" in text
    assert "It is not asked to claim that the task is complete; it is asked to be right when it does" in text
    assert "the program has to keep sending control steps while the monitor needs to look" in text
    # A later session of an actor that was given a package is told the same, whatever its first text said.
    note = " ".join(reuse_round.completion_note().split())
    assert note.startswith("## The monitor and the end of an episode")
    assert "asks for `declare_done` when its evidence carries `supported`" in note
    assert "If the task text of your first session did not say it" in note and "it is part of the task now" in note
    lowered = (text + note).lower()
    assert not [word for word in (*OPERATOR_WORDS, *ROUND_5_WORDS, *ROUND_6_WORDS) if word in lowered]


def test_a_session_without_a_package_is_handed_what_it_was_handed_before(tmp_path):
    stage = Stage(tmp_path)

    handed = stage.prepare()

    assert handed.manifest["package"] is None and handed.manifest["reuse"] is False and handed.manifest["evidence_digest"] == []
    assert handed.manifest["account_interface"] is False and not (handed.workspace / "package").exists() and not (handed.workspace / "evidence").exists()
    assert (handed.workspace / "task.md").read_text() == development.task_text(language=LANGUAGE, episodes=("0001",), limits=LIMITS, previous=False, feedback=())


def test_the_session_of_a_fresh_actor_is_told_what_it_left_out_and_that_its_copy_of_the_package_is_not_what_runs(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _fresh(stage)
    stage.play(
        _write("/work/out/program.py", OWN),
        _write("/work/out/skill_model.json", json.dumps(skill_model.example_model())),
        _write("/work/out/reuse.md", "## Reused as it is\n- turn: as the README describes it\n"),
        _write("/work/package/arm.py", ARM + "\nEDITED = True\n"),  # the copy for reading, changed by the session
    )
    ledger = stage.ledger()

    told = development.run_actor(stage.where, CAMPAIGN, session="0003", ledger=ledger, home=stage.home)

    assert told["status"] == "ok" and [entry["path"] for entry in told["handed_over"]] == ["program.py", "reuse.md", "skill_model.json"]
    # What a fresh actor is asked for with its code, and which of it came.
    assert told["learning_records"] == {"asked": list(reuse_round.REUSE_RECORDS), "missing": ["expected_outcomes.md", "lessons.md"]}
    assert told["package_copy_in_workspace"] == {"label": "arm-1", "changed_or_removed": ["arm.py"]}
    # What runs is assembled from the registered package: the edit of the copy is in no part of it.
    assembled = program_of_session(stage.where, "0003").read_text()
    assert "EDITED" not in assembled and assembled == skill_package.assemble(stage.where.host_only / "dev" / "packages" / "arm-1", OWN)


# ---------------------------------------------------------------------------- what runs
def test_what_runs_for_a_session_with_a_package_is_the_source_assembled_by_the_host(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _reused(stage)
    package_dir = stage.where.host_only / "dev" / "packages" / "arm-1"

    plan = revision_plan(stage.where, session="0003", name="other-dev-0001", seed_plan=_seed_plan(stage), bounds=Bounds())

    assembled = stage.where.host_only / "dev" / "0003" / "assembled" / "program.py"
    assert plan.program == assembled == program_of_session(stage.where, "0003")
    assert assembled.read_text() == skill_package.assemble(package_dir, OWN) and stat.S_IMODE(os.stat(assembled).st_mode) == 0o600
    assert plan.program_sha256 == hashlib.sha256(assembled.read_bytes()).hexdigest()
    assert "assembled with the skill package it was handed" in plan.note and plan.planned and plan.monitored
    # The declaration names functions of the package and functions of the session: checked on the assembled source.
    assert development.hand_over_refusals(plan, TOOLS) == []
    record = json.loads((assembled.parent / "reuse_record.json").read_text())
    assert record["session"] == "0003" and record["package_label"] == "arm-1" and record["assembled_sha256"] == plan.program_sha256
    assert record["reused_unchanged"] == sorted(_SELECTED) and record["rewritten"] == [] and record["unused"] == []
    assert record["added"] == sorted(_name(chunk) for chunk in _CHUNKS if chunk.startswith("def ") and _name(chunk) not in _SELECTED)
    assert record["called_from_actor_code"] == {"joints": {"calls": 1, "by": ["observe"]}, "turn": {"calls": 1, "by": ["press_execute"]}}
    assert not [path for path in (stage.where.workspaces / "dev-0003-actor").rglob("*") if path.name == "reuse_record.json" or "assembled" in path.parts]
    # A session that was given no package runs its own program.py, as before.
    assert program_of_session(stage.where, "0002") == stage.where.host_only / "dev" / "0002" / "actor_out" / "program.py"


def test_the_assembled_source_runs_as_the_one_program_it_is(tmp_path):
    """The package and the session's own functions, composed with the declaration, run an episode like the undivided example."""
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _reused(stage)
    plan = revision_plan(stage.where, session="0003", name="other-dev-0001", seed_plan=_seed_plan(stage), bounds=Bounds())
    (tmp_path / "rig").mkdir()
    rig = Rig(tmp_path / "rig")

    composed = skill_model.compose(plan.program.read_text(), plan.skill_model.read_text(), ordering="guided", bounds=Bounds())
    report = run_episode(
        adapter=rig.adapter, task_ref=rig.task_ref, seed=1, program_source=composed,
        process_limits=ProcessLimits(program_s=60.0, monitor_callback_s=30.0), planner=True,
    )

    assert report.valid, report.invalid_reasons
    result = dict(report.program.result)
    assert result["goal_observed"] is True and [list(plan_) for plan_ in result["plans"]] == [["raise_arm", "press"], ["press"]]


def test_what_is_wrong_with_such_a_hand_over_is_told_by_the_lines_of_the_file_its_writer_wrote(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    broken = OWN + "\nstart = joints()\n"  # a tool is reached while the source is loaded
    _reused(stage, program=broken)

    plan = revision_plan(stage.where, session="0003", name="other-dev-0001", seed_plan=_seed_plan(stage), bounds=Bounds())
    refusals = development.hand_over_refusals(plan, TOOLS)

    line = broken.splitlines().index("start = joints()") + 1
    assert any(text.startswith(f"program.py, line {line}: `joints` is called while the source is loaded") for text in refusals), refusals
    record = json.loads((plan.program.parent / "reuse_record.json").read_text())
    assert record["called_from_actor_code"]["joints"] == {"calls": 2, "by": ["observe", "<top level>"]}


def test_a_session_that_rewrites_a_function_of_the_package_runs_its_own_and_the_record_says_so(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    own_turn = next(chunk for chunk in _CHUNKS if _name(chunk) == "turn").replace("target[index] + by", "target[index] + by * 1.0")
    _reused(stage, program=OWN + "\n\n" + own_turn + "\n")

    plan = revision_plan(stage.where, session="0003", name="other-dev-0001", seed_plan=_seed_plan(stage), bounds=Bounds())

    record = json.loads((plan.program.parent / "reuse_record.json").read_text())
    assert record["rewritten"] == ["turn"] and "turn" not in record["reused_unchanged"] and "turn" not in record["called_from_actor_code"]
    assert record["lines"]["rewritten_by_the_session"] == 5 and development.hand_over_refusals(plan, TOOLS) == []
    assert plan.program.read_text().count("def turn(index, by):") == 2  # the package's first, the session's after it: the later one runs


def test_nothing_is_planned_when_the_registered_package_is_no_longer_the_one_that_was_handed(tmp_path):
    stage = Stage(tmp_path)
    _registered(stage, tmp_path)
    _reused(stage)
    kept = stage.where.host_only / "dev" / "packages" / "arm-1"

    (kept / "arm.py").write_text(ARM + "\nEXTRA = 1\n")
    with pytest.raises(ValueError, match="not a usable skill package"):  # a file is not what the manifest names
        revision_plan(stage.where, session="0003", name="x", seed_plan=_seed_plan(stage), bounds=Bounds())
    (kept / "arm.py").write_text(ARM)
    manifest = json.loads((kept / "package.json").read_text())
    (kept / "package.json").write_text(json.dumps({**manifest, "notes": "edited afterwards"}))
    with pytest.raises(ValueError, match="is not the one session 0003 was handed"):
        revision_plan(stage.where, session="0003", name="x", seed_plan=_seed_plan(stage), bounds=Bounds())


def test_a_bundle_with_a_package_is_frozen_and_checked_by_the_assembled_program(tmp_path):
    stage = Stage(tmp_path)
    registered = _registered(stage, tmp_path)
    _reused(stage)
    plan = revision_plan(stage.where, session="0003", name="other-dev-0001", seed_plan=_seed_plan(stage), bounds=Bounds())
    _episode_on_record(stage, plan, bundle="a" * 64)

    frozen = development.freeze_bundle(
        stage.where, session="0003", episode="other-dev-0001", by="Agent B", note="n", label="round-7", bundle_hash_of=lambda other: "c" * 64
    )

    assert frozen["program_sha256"] == plan.program_sha256 != hashlib.sha256(OWN.encode()).hexdigest()
    assert frozen["package"] == {"label": "arm-1", "name": "arm", "manifest_sha256": registered["manifest_sha256"]}
    check = development.check_plan(stage.where, seed=5, name="round7-val", seed_plan=_seed_plan(stage), label="round-7", bounds=Bounds())
    assert check.purpose == "frozen_check" and check.program == plan.program and check.expected_bundle_hash == "a" * 64


# ------------------------------------------------------------------------------ the review
def _records(stage: Stage):
    first = test_replay.write_record(stage.where.public / "run-a", judged=True, bundle="a" * 64)
    second = test_replay.write_record(stage.where.public / "run-b", judged=True, bundle="a" * 64)
    return {"0009": first, "0010": second}


def test_a_review_workspace_holds_the_hand_over_the_compact_evidence_and_the_guides_and_nothing_else(tmp_path):
    stage = Stage(tmp_path)
    _handed_over(stage)

    handed = prepare_review(
        stage.where, label="round-7", session="0002", language=LANGUAGE, episodes=_records(stage), curate=True,
        api_text="# Public tools of a program\n", search_bounds=Bounds(),
    )

    workspace = handed.workspace
    assert workspace == stage.where.workspaces / "review-round-7"
    assert sorted(path.name for path in workspace.iterdir()) == ["api.md", "evidence", "handed_over", "monitor_guide.md", "out", "skill_guide.md", "task.md"]
    assert sorted(path.name for path in (workspace / "handed_over").iterdir()) == ["monitor.py", "monitor_spec.json", "program.py", "skill_model.json"]
    assert (workspace / "handed_over" / "program.py").read_text() == skill_model.EXAMPLE_PROGRAM
    assert sorted(path.name for path in (workspace / "evidence").iterdir()) == ["0009.json", "0010.json", "index.md"]
    assert [path.name for path in (workspace / "out").iterdir()] == ["package"] and list((workspace / "out" / "package").iterdir()) == []
    assert (workspace / "task.md").read_text() == reuse_round.review_text(
        language=LANGUAGE, session="0002", episodes=("0009", "0010"), curate=True, guides=("skill_guide.md", "monitor_guide.md", "api.md")
    )
    # No export, no image, nothing of the host and nothing of another session.
    assert not list(workspace.rglob("*.png")) and not (workspace / "episodes").exists()
    texts = "\n".join(stage.texts(workspace).values())
    for word in ("task_success", "a_joint_only_the_host_names", "motion_reference", str(stage.where.host_only), "lessons"):
        assert word not in texts, word
    for name, text in stage.texts(workspace).items():
        for key in sorted(HOST_ONLY_KEYS - {"seed", "info", "done", "joints"}):
            assert f'"{key}"' not in text, (name, key)
    manifest = json.loads((stage.where.host_only / "dev" / "review-round-7" / "handover.json").read_text())
    assert manifest["session"] == "0002" and manifest["curate"] is True and manifest["guides"] == ["skill_guide.md", "monitor_guide.md", "api.md"]
    assert manifest["evidence"] == ["evidence/0009.json", "evidence/0010.json", "evidence/index.md"] and manifest["tool_names"] == list(TOOLS)
    with pytest.raises(FileExistsError):  # a review is prepared once
        prepare_review(stage.where, label="round-7", session="0002", language=LANGUAGE, episodes={})
    with pytest.raises(ValueError, match="handed over nothing"):
        prepare_review(stage.where, label="other", session="0007", language=LANGUAGE, episodes={})
    with pytest.raises(ValueError, match="labelled by letters"):
        prepare_review(stage.where, label="a/b", session="0002", language=LANGUAGE, episodes={})
    plain = prepare_review(stage.where, label="plain", session="0002", language=LANGUAGE, episodes=_records_again(stage))
    assert sorted(path.name for path in plain.workspace.iterdir()) == ["evidence", "handed_over", "monitor_guide.md", "out", "task.md"]
    assert list((plain.workspace / "out").iterdir()) == [] and "package/" not in (plain.workspace / "task.md").read_text()


def _records_again(stage: Stage):
    return {"0009": stage.where.public / "run-a"}


def _play_review(stage: Stage, *steps) -> None:
    scenario = {"sessions": [{"when": "reviewer of a skill model", "steps": [{"event": INIT}, *steps, {"event": RESULT}]}]}
    (stage.where.config / "scenario.json").write_text(json.dumps(scenario))


def test_a_review_session_is_one_of_the_reviewer_role_and_its_package_is_looked_at_not_registered(tmp_path):
    stage = Stage(tmp_path)
    _handed_over(stage)
    prepare_review(stage.where, label="round-7", session="0002", language=LANGUAGE, episodes=_records(stage), curate=True, search_bounds=Bounds())
    _play_review(
        stage,
        _write("/work/out/review.md", "# Findings\n1. **verified** ...\n"),
        _write("/work/out/claims.json", "[]"),
        _write("/work/out/validation_requirements.md", "a run from a start where ...\n"),
        _write("/work/out/package/package.json", json.dumps({"name": "arm", "from_session": "0002", "files": ["arm.py"]})),
        _write("/work/out/package/arm.py", ARM),
        _write("/work/out/package/README.md", README),
    )
    ledger = stage.ledger(window=False)  # a review opens no development window and needs none

    told = run_review(stage.where, CAMPAIGN, label="round-7", ledger=ledger, home=stage.home)

    assert told["status"] == "ok" and told["session_reviewed"] == "0002" and told["curate"] is True
    started = [entry for entry in ledger.entries if entry["entry"] == "session_start"]
    assert [(entry["role"], entry["phase"]) for entry in started] == [("skill_reviewer", "confirmation")]
    assert ledger.development_window_started_at is None and ledger.spent_tokens == 150
    seen = json.loads((stage.where.config / "last-session.json").read_text())
    assert reuse_round.REVIEW_SYSTEM in seen["argv"] and seen["prompt"] == reuse_round.REVIEW_PROMPT
    kept = stage.where.host_only / "dev" / "review-round-7" / "review_out"
    assert [entry["path"] for entry in told["handed_over"]] == [
        "claims.json", "package/README.md", "package/arm.py", "package/package.json", "review.md", "validation_requirements.md",
    ]
    assert (kept / "package" / "arm.py").read_text() == ARM and stat.S_IMODE(os.stat(kept / "review.md").st_mode) == 0o600
    assert told["review_files"] == {"asked": [*reuse_round.REVIEW_FILES, "package/package.json"], "missing": []}
    # The package is looked at against the program of the session that was reviewed; nothing is registered by a review.
    assert told["package"]["problems"] == [] and told["package"]["against_source"]["identical"] == 5
    assert not (stage.where.host_only / "dev" / "packages").exists()
    assert json.loads((stage.where.host_only / "dev" / "review-round-7" / "session.json").read_text())["status"] == "ok"
    registered = register_package(stage.where, "arm-1", kept / "package", from_session="0002", by="Agent B (operator)", note="from the review round-7")
    assert registered["check"]["against_source"]["identical"] == 5


def test_a_review_that_selects_by_name_writes_no_code_and_the_host_copies_it_from_the_hand_over(tmp_path):
    stage = Stage(tmp_path)
    _handed_over(stage)
    prepare_review(stage.where, label="round-7", session="0002", language=LANGUAGE, episodes=_records(stage), curate=True)
    manifest = {"name": "arm", "from_session": "0002", "files": [{"path": "arm.py", "select": ["raise_execute", "raise_candidates", "raise_predict", "raised"]}]}
    _play_review(
        stage,
        _write("/work/out/review.md", "# Findings\n"),
        _write("/work/out/claims.json", "[]"),
        _write("/work/out/validation_requirements.md", "a run ...\n"),
        _write("/work/out/package/package.json", json.dumps(manifest)),
        _write("/work/out/package/README.md", README),
    )

    told = run_review(stage.where, CAMPAIGN, label="round-7", ledger=stage.ledger(window=False), home=stage.home)

    kept = stage.where.host_only / "dev" / "review-round-7" / "review_out" / "package"
    # The review handed over a manifest and a README; the file is the host's copy of what the selection needs.
    assert [entry["path"] for entry in told["handed_over"] if entry["path"].startswith("package/")] == ["package/README.md", "package/package.json"]
    written = told["package_files_written_by_the_host"]["arm.py"]
    assert written["selected"] == ["raise_execute", "raise_candidates", "raise_predict", "raised"]
    assert written["functions"] == ["joints", "turn", "raise_candidates", "raise_predict", "raise_execute", "raised"]  # in the order of the program
    assert written["statements_at_the_top_level"] == 1 and "press_execute" in written["functions_left_out"] and "observe" in written["functions_left_out"]
    text = (kept / "arm.py").read_text()
    assert text.startswith("RAISED = 0.04\n") and "JOINTS" not in text and stat.S_IMODE(os.stat(kept / "arm.py").st_mode) == 0o600
    assert told["package"]["problems"] == [] and told["package"]["against_source"] == {
        "identical": 6, "changed": 0, "new": 0, "statements_at_the_top_level": {"identical": 1, "other": 0},
    }
    registered = register_package(stage.where, "arm-1", kept, from_session="0002", by="Agent B (operator)", note="from the review round-7")
    assert registered["check"]["functions"]["raised"] == {"file": "arm.py", "lines": 5, "against_source": "identical"}


def test_a_review_that_left_something_out_is_told_and_one_the_ledger_refuses_is_not_started(tmp_path):
    stage = Stage(tmp_path)
    _handed_over(stage)
    prepare_review(stage.where, label="round-7", session="0002", language=LANGUAGE, episodes=_records(stage), curate=True)
    _play_review(stage, _write("/work/out/review.md", "# Findings\n"), _write("/work/out/claims.json", ""))
    ledger = stage.ledger(window=False)

    told = run_review(stage.where, CAMPAIGN, label="round-7", ledger=ledger, home=stage.home)

    # An empty file is not a hand-over; a package that was asked for and not written is missing, and nothing is checked.
    assert told["review_files"]["missing"] == ["claims.json", "validation_requirements.md", "package/package.json"] and told["package"] is None
    prepare_review(stage.where, label="second", session="0002", language=LANGUAGE, episodes=_records_again(stage))
    refused = run_review(stage.where, CAMPAIGN, label="second", ledger=ledger, home=stage.home, estimate_tokens=ledger.remaining_tokens + 1)
    assert refused["status"] == "not_started" and refused["reasons"] == ["ledger:estimate_beyond_what_is_left"]
    assert not (stage.where.host_only / "dev" / "review-second" / "review_out").exists()


# ------------------------------------------------------------------------- the command line
def _main(stage: Stage, *arguments: str) -> int:
    return development.main(
        [arguments[0], "--run-root", str(stage.where.root), "--config-dir", str(stage.where.config), "--ledger", str(stage.where.ledger), *arguments[1:]]
    )


def test_the_command_line_registers_a_package_from_a_directory_or_from_a_review(tmp_path, capsys):
    stage = Stage(tmp_path)
    _handed_over(stage)
    source = _package_source(tmp_path)

    assert _main(stage, "package", "--label", "arm-1", "--source", str(source), "--session", "0002", "--by", "Agent B (operator)", "--note", "n") == 0
    told = json.loads(capsys.readouterr().out)
    assert told["label"] == "arm-1" and told["from_session"] == "0002" and told["check"]["against_source"]["identical"] == 5
    # Without --session a package from a directory is compared with nothing; its own manifest says where it is from.
    assert _main(stage, "package", "--label", "arm-2", "--source", str(source), "--by", "b", "--note", "n") == 0
    plain = json.loads(capsys.readouterr().out)
    assert plain["from_session"] == "0002" and plain["check"]["against_source"] is None
    # From a review: the package the review handed over, compared with the hand-over that was reviewed.
    review = stage.where.host_only / "dev" / "review-round-7"
    (review / "review_out" / "package").mkdir(parents=True)
    for path in source.iterdir():
        (review / "review_out" / "package" / path.name).write_text(path.read_text())
    (review / "handover.json").write_text(json.dumps({"session": "0002"}))
    assert _main(stage, "package", "--label", "arm-3", "--from-review", "round-7", "--by", "b", "--note", "n") == 0
    assert json.loads(capsys.readouterr().out)["check"]["against_source"]["identical"] == 5
    assert _main(stage, "package", "--label", "arm-3", "--from-review", "round-7", "--by", "b", "--note", "n") == 2
    assert json.loads(capsys.readouterr().out)["refused"] == ["package_not_registered"]
    for bad in (("--label", "arm-4"), ("--label", "arm-4", "--source", str(source), "--from-review", "round-7")):
        with pytest.raises(SystemExit):
            _main(stage, "package", *bad, "--by", "b", "--note", "n")


def test_the_task_that_is_worked_on_is_the_one_of_the_named_plan(tmp_path, capsys):
    stage = Stage(tmp_path)
    listed = plans()

    # The first record of a second task of the scene family, by the operator's look-only program.
    for name, task_id, task_name in (
        ("bottle-on-cabinet-collection", 2, "put_the_wine_bottle_on_top_of_the_cabinet"),
        ("bowl-in-top-drawer-collection", 3, "open_the_top_drawer_and_put_the_bowl_inside"),
    ):
        plan = listed[name]
        assert (plan.suite, plan.task_id, plan.task_name, plan.init_mode, plan.seed) == ("libero_goal_swap", task_id, task_name, "seeded", 1)
        assert plan.purpose == "development_collection" and plan.program.name == "look_only.py" and not plan.monitored and not plan.planned
        assert hashlib.sha256(plan.program.read_bytes()).hexdigest() == plan.program_sha256
    look = listed["bottle-on-cabinet-collection"].program.read_text()
    assert "get_robot_state()" in look and "move_to_joints(" in look
    for tool in ("segment_text", "move_to_pose", "close_gripper", "open_gripper", "solve_ik"):
        assert tool not in look, tool  # it looks and keeps the arm where it is: nothing of a task is attempted
    with pytest.raises(SystemExit):
        _main(stage, "status", "--plan", "no-such-plan")
    assert "--plan names one of" in capsys.readouterr().err
    assert _main(stage, "status", "--plan", "bowl-in-top-drawer-collection") == 0


def test_the_top_drawer_task_has_a_plan_from_the_benchmarks_saved_starts_beside_the_seeded_one():
    """Framework 0.32.0 (the study of PROJECT.md D73): a start the host sets up before an episode is a file of saved
    states, which only a plan that restores saved states can begin from. The third learning task of the study is run
    from the benchmark's own saved starts like the first one, so that a development trial can be set up for it; the
    plan of framework 0.12.0, which places things procedurally for a seed, stays as it was registered."""
    listed = plans()
    saved, seeded = listed["bowl-in-top-drawer-saved-collection"], listed["bowl-in-top-drawer-collection"]
    assert (saved.suite, saved.task_id, saved.task_name, saved.init_mode, saved.seed) == ("libero_goal_swap", 3, "open_the_top_drawer_and_put_the_bowl_inside", "saved", 1)
    assert saved.purpose == "development_collection" and saved.program == seeded.program and saved.program_sha256 == seeded.program_sha256
    assert (saved.step_budget, saved.wall_clock_s, saved.monitored, saved.planned) == (seeded.step_budget, seeded.wall_clock_s, False, False)
    assert seeded.init_mode == "seeded"
    # a variation that is a file of saved starts goes with it, and is refused for the seeded plan
    import dataclasses
    from pathlib import Path

    variation = {"scene_variant": Path("/somewhere/starts.npy"), "scene_variant_sha256": "0" * 64, "scene_variant_label": "a start the host set up"}
    assert dataclasses.replace(saved, **variation).scene_variant_label == "a start the host set up"
    with pytest.raises(ValueError, match="init_mode saved"):
        dataclasses.replace(seeded, **variation)
