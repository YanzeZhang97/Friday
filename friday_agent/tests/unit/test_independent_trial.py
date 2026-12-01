"""The workspaces of an independent trial of another method, developed from one start (framework 0.36.0).

The user's decision of 2026-11-30 (PROJECT.md D88): the first session is given "the task instruction, the two shared
quality principles, the upright-bowl requirement, the pinned ASPIRE release, the matching API documentation and one
look at the initial scene"; a session after a development failure "only its own full public run record, whether the
task completed, and the `met` or `violated` verdict for each of the two quality principles".
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from test_transfer_round import LANGUAGE, LIMITS, public_record, release

from friday_agent import independent_trial, quality_principles, trajectory

PREFERENCE = "The bowl should end upright."
# Words of the host's side and of another method that no text of the trial may hold.
NOT_TOLD = ("Friday", "skill model", "monitor", "tracking", "check_release", "execute_release", "threshold of", "contacts", "bottle", "cream", "has not been run", "d02", "seed")


def texts(**changes):
    told = {
        "language": LANGUAGE, "limits": LIMITS, "observation": ["observation.md", "agentview.png"], "preferences": (PREFERENCE,), "release": "fa00f0e", "files": 341,
        "session_tokens": 1_000_000, "allowance_tokens": 2_969_602, "repair_sessions": 1, "revisions_left": 5, "runs_after": 6,
    }
    return {**told, **changes}


def test_the_first_text_tells_the_task_the_principles_of_the_roles_the_preference_and_the_one_look():
    text = independent_trial.first_text(**texts())

    assert f"> {LANGUAGE}" in text and text.startswith("# Preparation of a task\n")
    assert quality_principles.block((PREFERENCE,), 2) in text  # the same words the three roles of a cycle are given
    for line in quality_principles.lines_of(2):
        assert line in text
    assert "You receive no execution feedback during this session. What you hand over is frozen before its first run." in text
    assert "The first run of what you hand over starts from this start." in text and "The runs that count start from other starts of the same task" in text
    assert "commit `fa00f0e`: its 341 tracked files" in text and "`program.py`" in text
    for word in NOT_TOLD:
        assert word not in text, word


def test_the_text_says_how_a_hand_over_is_used_and_what_each_session_and_the_trial_may_spend():
    first = independent_trial.first_text(**texts())
    last = independent_trial.revision_text(**texts(revisions_left=0, session_tokens=412_000), attempts=["attempt-1", "attempt-2"])

    assert "**Development run.** The frozen code runs once from the start you were shown." in first
    assert "If that run completes the task and meets the requirements, development ends" in first
    assert "whether it was met or violated" in first and "At most\n   5 such revision(s) can still be made after this session." in first
    assert "runs once from each of 6 other starts of this task" in first and "Nothing of those runs is told to any session." in first
    assert "This session may use 1,000,000 tokens" in first and "together may use\n2,969,602 tokens" in first
    assert "no further revision is made: this session is the last" in last and "This session may use 412,000 tokens" in last


def test_a_revision_is_told_of_its_own_runs_their_whole_records_and_the_two_words_and_nothing_else():
    text = independent_trial.revision_text(**texts(revisions_left=4), attempts=["attempt-1"])

    assert text.startswith("# A revision of a task program\n")
    assert "Your code has been frozen and run 1 time(s), each time once from the start you were shown." in text
    assert "- `runs/`: the whole public record of each run of your code" in text and "  - `runs/attempt-1/`" in text
    assert "`met` or `violated`. It tells no measurement, no threshold and no\n  remedy" in text
    assert "What to investigate in the records and what to change are yours to decide." in text
    assert "`/work/out` holds a copy of what ran last." in text
    for word in (*NOT_TOLD[:6], "bottle", "cream", "has not been run", "d02", "undetermined", "validation"):
        assert word not in text, word
    with pytest.raises(ValueError, match="names the runs"):
        independent_trial.revision_text(**texts(), attempts=[])


def test_the_feedback_is_completion_and_one_word_for_each_principle():
    text = independent_trial.feedback_text([
        {"name": "attempt-1", "completed": False, "principles": {1: "violated", 2: "met"}},
        {"name": "attempt-2", "completed": True, "principles": {1: "met", 2: "violated"}},
    ])

    assert "- Run `attempt-1`: at its end the task was not completed. Principle 1: violated. Principle 2: met.\n" in text
    assert "- Run `attempt-2`: at its end the task was completed. Principle 1: met. Principle 2: violated.\n" in text
    assert not any(character.isdigit() for character in text.replace("attempt-1", "").replace("attempt-2", "").replace("Principle 1", "").replace("Principle 2", ""))  # no measurement
    # A word the user did not name is not told: the operator asks first.
    with pytest.raises(ValueError, match="met` or `violated"):
        independent_trial.feedback_text([{"name": "attempt-1", "completed": True, "principles": {1: "met", 2: "undetermined"}}])
    with pytest.raises(ValueError):
        independent_trial.feedback_text([{"name": "attempt-1", "completed": True, "principles": {1: "met"}}])


def prepared(tmp_path, session="first", **more):
    repository, commit = release(tmp_path / session)[:2]
    look = tmp_path / "public" / f"look-{session}"
    if not look.exists():
        public_record(look)
    return independent_trial.prepare(
        workspace=tmp_path / "workspaces" / f"dev-{session}-actor",
        session_dir=tmp_path / "host_only" / "dev" / session,
        session=session,
        language=LANGUAGE,
        limits=LIMITS,
        api_text="# Public tools of a program\n\n## generate_grasps(x)\n\n## plan_motion(x)\n",
        tool_names=("generate_grasps", "plan_motion"),
        look_from=look,
        repository=repository,
        commit=commit,
        preferences=(PREFERENCE,),
        session_tokens=1_000_000,
        allowance_tokens=2_969_602,
        repair_sessions=1,
        revisions_left=5,
        runs_after=6,
        plan="bowl-in-top-drawer-saved-collection",
        unavailable_tools={"the grasp-proposal service is unavailable on this host": ["generate_grasps"]},
        check_key=b"k" * 16,
        **more,
    )


def test_the_first_workspace_holds_the_task_the_tools_the_release_and_the_look_and_nothing_of_a_run(tmp_path):
    told = prepared(tmp_path)
    workspace = tmp_path / "workspaces" / "dev-first-actor"

    assert sorted(path.name for path in workspace.iterdir()) == ["api.md", "observation", "out", "release", "task.md"]
    assert list((workspace / "out").iterdir()) == []
    assert (workspace / "release" / "README.md").read_text() == "the release\n" and not (workspace / "release" / "runs.log").exists()
    assert "generate_grasps" in (workspace / "api.md").read_text().split("## generate_grasps")[0]  # which tools this host cannot answer
    assert (told["scope"], told["method"], told["hands_over"], told["monitor_required"], told["skill_model"]) == ("independent_trial_first_preparation", "aspire", ["program.py"], False, False)
    assert [entry["text"] for entry in told["requirements"]] == [*quality_principles.lines_of(2), PREFERENCE]
    assert told["quality_principles"]["version"] == 2 and told["session_prompts"]["system"] == independent_trial.SYSTEM
    assert (told["session_tokens"], told["allowance_tokens"], told["revisions_left_after_this_session"], told["runs_after_development"]) == (1_000_000, 2_969_602, 5, 6)
    record = json.loads((tmp_path / "host_only" / "dev" / "first" / "handover.json").read_text())
    assert record["files"] == told["files"] and json.loads((tmp_path / "host_only" / "dev" / "first" / "check_codes.json").read_text()) == {}
    for path in workspace.rglob("*"):
        assert path.stat().st_mode & 0o077 == 0


def test_a_revision_workspace_holds_the_last_hand_over_the_export_of_every_run_and_the_feedback(tmp_path, monkeypatch):
    seen = []

    def export(public_dir, out_dir, *, program_source, frame_stride, check_key):
        seen.append((public_dir, program_source, frame_stride, check_key))
        out_dir.mkdir(parents=True)
        (out_dir / "README.md").write_text("what every file is\n")
        return SimpleNamespace(codes={"media/keyframes/000001-before/agentview.png": "AB12"}, index={})

    monkeypatch.setattr(trajectory, "export_trajectory", export)
    previous = tmp_path / "earlier" / "actor_out"
    previous.mkdir(parents=True)
    (previous / "program.py").write_text("result = 2\n")
    (previous / "notes.md").write_text("what I assumed\n")
    attempts = [
        {"name": "attempt-1", "public": tmp_path / "public" / "run-1", "program": "result = 1\n", "completed": False, "principles": {1: "violated", 2: "met"}},
        {"name": "attempt-2", "public": tmp_path / "public" / "run-2", "program": "result = 2\n", "completed": True, "principles": {1: "met", 2: "violated"}},
    ]

    told = prepared(tmp_path, "second", previous=previous, attempts=attempts)
    workspace = tmp_path / "workspaces" / "dev-second-actor"

    assert sorted(path.name for path in workspace.iterdir()) == ["api.md", "feedback.md", "observation", "out", "previous", "release", "runs", "task.md"]
    assert (workspace / "previous" / "program.py").read_text() == (workspace / "out" / "program.py").read_text() == "result = 2\n"
    assert sorted(path.name for path in (workspace / "runs").iterdir()) == ["attempt-1", "attempt-2"]
    assert [(entry[0].name, entry[1], entry[2]) for entry in seen] == [("run-1", "result = 1\n", 20), ("run-2", "result = 2\n", 20)]
    assert seen[0][3] != seen[1][3]  # a key of its own for every run: images of the same name get different codes
    assert "Principle 1: violated. Principle 2: met." in (workspace / "feedback.md").read_text()
    assert told["scope"] == "independent_trial_revision_after_its_own_runs" and told["session_prompts"]["system"] == independent_trial.SYSTEM_REVISION
    assert told["feedback"] == {"attempt-1": {"completed": False, "principles": {"1": "violated", "2": "met"}}, "attempt-2": {"completed": True, "principles": {"1": "met", "2": "violated"}}}
    assert told["out_seeded"] == ["notes.md", "program.py"] and sorted(told["runs"]) == ["attempt-1", "attempt-2"]
    codes = json.loads((tmp_path / "host_only" / "dev" / "second" / "check_codes.json").read_text())
    assert sorted(codes) == ["runs/attempt-1/media/keyframes/000001-before/agentview.png", "runs/attempt-2/media/keyframes/000001-before/agentview.png"]


def test_a_first_session_is_given_no_run_and_a_revision_names_what_ran_last(tmp_path):
    with pytest.raises(ValueError, match="a first session neither"):
        prepared(tmp_path, "third", attempts=[{"name": "attempt-1", "public": tmp_path, "program": "", "completed": False, "principles": {1: "met", 2: "met"}}])
    with pytest.raises(ValueError, match="a first session neither"):
        prepared(tmp_path, "fourth", previous=tmp_path)


def test_a_session_that_corrects_a_refused_first_hand_over_gets_its_files_back_and_the_refusals(tmp_path):
    refused = tmp_path / "refused" / "actor_out"
    refused.mkdir(parents=True)
    (refused / "program.py").write_text("result = undefined_name\n")

    told = prepared(tmp_path, "corrects", refusals=["program.py reads `undefined_name`, which nothing gives"], previous_out=refused)
    workspace = tmp_path / "workspaces" / "dev-corrects-actor"

    assert (workspace / "out" / "program.py").read_text() == "result = undefined_name\n"
    assert "## What the static check refused" in (workspace / "task.md").read_text() and "undefined_name" in (workspace / "task.md").read_text()
    assert told["refusals_told"] and told["out_seeded"] == ["program.py"]
