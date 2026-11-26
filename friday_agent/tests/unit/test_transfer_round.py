"""What the two preparation sessions of a frozen-transfer pilot are handed, and freezing before a first run (framework 0.28.0)."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest
from test_development import Stage, _episode_on_record, _handed_over_with_monitor, _seed_plan

from friday_agent import development, transfer_round
from friday_agent.libero_episode import plans
from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import RowWriter

LANGUAGE = "Put the bowl on the plate"
LIMITS = {"step_budget": 4500, "settle_steps": 10, "wall_clock_s": 1800.0}
LOOKING_DOWN = (0.0, 1.0, 0.0, 0.0)  # w, x, y, z: the camera's axis points down the robot's z


def public_record(directory, *, later_rows: bool = True):
    """A public record whose reset holds two cameras and the robot's state; a table 1 m below the scene camera with a box on it."""
    depth = np.full((40, 60), 1.0)
    depth[18:22, 28:32] = 0.9  # a thing 10 cm high in the middle of the frame
    rgb = np.zeros((40, 60, 3), dtype=np.uint8)
    rgb[18:22, 28:32] = (200, 10, 10)

    def camera(name):
        return {
            "$type": "CameraObservation",
            "frame": f"camera/{name}",
            "rgb": rgb,
            "depth_m": depth,
            "intrinsics": np.array([[60.0, 0.0, 30.0], [0.0, 60.0, 20.0], [0.0, 0.0, 1.0]]),
            "camera_pose": {"$type": "Pose", "frame": "robot_base", "position": np.array([0.6, 0.0, 1.0]), "quaternion_wxyz": np.array(LOOKING_DOWN)},
        }

    robot = {
        "base_frame": "robot_base",
        "end_effector_poses": {"primary": {"position": np.array([0.45, 0.0, 0.26]), "quaternion_wxyz": np.array([0.0, 1.0, 0.0, 0.0])}},
        "joint_positions": {"primary": np.zeros(7)},
        "gripper_positions": {"primary": 0.97},
    }
    writer = RowWriter(directory, PUBLIC_RECORD)
    writer.write("reset", {"task": {"language": LANGUAGE}, "observation": {"cameras": {"agentview": camera("agentview"), "robot0_eye_in_hand": camera("robot0_eye_in_hand")}, "robot_state": robot}})
    if later_rows:
        writer.write("step", {"step_index": 1, "action": {"secret_of_a_later_row": "ACTION-TAKEN-LATER"}, "outcome": "OUTCOME-LABEL"})
    writer.close()
    return directory


def common(**changes):
    told = {"language": LANGUAGE, "limits": LIMITS, "observation": ["observation.md", "agentview.png"], "runs": 5, "allowance_tokens": 1_000_000, "repair_sessions": 1}
    return transfer_round.common_text(**{**told, **changes})


# ------------------------------------------------------------------------------- the texts
def test_both_sessions_are_told_the_task_the_requirements_and_the_use_of_the_hand_over_in_the_same_words():
    shared = common()
    friday = transfer_round.friday_text(common=shared, package_files=["README.md", "code.py"], examples={"drawer": "Open it"}, notes=["lessons.md"], perception="P.")
    aspire = transfer_round.aspire_text(common=shared, release="fa00f0e", files=347)

    assert shared in friday and shared in aspire
    for text in transfer_round.REQUIREMENTS:
        assert f"> {text}" in shared
    flat = " ".join(shared.split())
    assert f"> {LANGUAGE}" in shared and "4500 control steps" in flat and "1,000,000 tokens" in flat and "each of 5 starts" in flat
    assert "frozen as it is, before it has run once" in flat and "nothing calls you" in flat
    # The requirement holds for the thing the task moves as well, and nothing names a place or a remedy.
    assert "the one the instruction names included" in flat and "released and at rest" in flat


def test_each_text_names_what_its_method_has_and_hands_over_and_nothing_of_the_other():
    shared = common()
    friday = transfer_round.friday_text(common=shared, package_files=["README.md", "code.py"], examples={"drawer": "Open it"}, notes=["lessons.md"], perception="P.")
    aspire = transfer_round.aspire_text(common=shared, release="fa00f0e", files=347)

    for name in transfer_round.FRIDAY_OUT:
        assert f"`{name}`" in friday
    assert "frozen" in friday and "`package/code.py`" in friday and "`examples/tasks/drawer/`" in friday and "declare_done" in friday
    assert "release/" not in friday and "ASPIRE" not in friday
    assert "`release/`" in aspire and "fa00f0e" in aspire and "347 tracked files" in " ".join(aspire.split()) and "binding `result`" in aspire
    assert "skill_model.json" not in aspire and "package/" not in aspire and "Friday" not in aspire
    # Neither text says whether a skill that moves something aside is needed.
    assert "nothing here says that this task needs one, and nothing says that it does not" in " ".join(friday.split())


# ------------------------------------------------------------------------------- the one look
def test_the_height_grid_keeps_the_highest_point_of_each_cell_in_the_robots_frame():
    depth = np.full((40, 60), 1.0)
    depth[18:22, 28:32] = 0.9
    intrinsics = np.array([[60.0, 0.0, 30.0], [0.0, 60.0, 20.0], [0.0, 0.0, 1.0]])
    grid, xs, ys, counts = transfer_round.height_grid(depth, intrinsics, transfer_round._matrix((0.6, 0.0, 1.0), LOOKING_DOWN))

    assert counts["pixels"] == 2400 and counts["cells"] == grid.size and 0 < counts["cells_with_a_point"] < grid.size
    seen = grid[~np.isnan(grid)]
    assert seen.min() == pytest.approx(0.0, abs=1e-9) and seen.max() == pytest.approx(0.1, abs=1e-9)
    row, column = np.unravel_index(np.nanargmax(grid), grid.shape)
    assert xs[row] == pytest.approx(0.6, abs=0.04) and ys[column] == pytest.approx(0.0, abs=0.04)  # under the camera, within the box and a cell


def test_the_one_look_is_the_reset_alone_and_carries_no_action_label_or_later_row(tmp_path):
    public = public_record(tmp_path / "public" / "look")
    names = transfer_round.write_observation(public, tmp_path / "observation")

    assert names == ["observation.md", "agentview.png", "robot0_eye_in_hand.png", "heightmap.csv", "heightmap.png", "robot_state.json"]
    text = "".join((tmp_path / "observation" / name).read_text() for name in names if not name.endswith(".png"))
    assert "ACTION-TAKEN-LATER" not in text and "OUTCOME-LABEL" not in text
    assert "nothing is labelled, classified or thresholded" in text
    state = json.loads((tmp_path / "observation" / "robot_state.json").read_text())
    assert state["end_effector_position"] == [0.45, 0.0, 0.26] and state["gripper_position"] == 0.97
    rows = (tmp_path / "observation" / "heightmap.csv").read_text().splitlines()
    assert rows[0].startswith("x\\y,") and len(rows) == 1 + 54  # 0.8 m of x in cells of 0.015 m
    assert "100" in rows[27].split(",") or any("100" in row.split(",") for row in rows[1:])  # the box, in millimetres


# ------------------------------------------------------------------------------- the workspaces
def release(tmp_path):
    repository = tmp_path / "release"
    (repository / "examples").mkdir(parents=True)
    (repository / "README.md").write_text("the release\n")
    (repository / "examples" / "one.py").write_text("result = 1\n")
    run = lambda *command: subprocess.run(["git", "-C", str(repository), *command], check=True, capture_output=True, text=True)  # noqa: E731
    run("init", "-q")
    run("-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", "-A")
    run("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "release")
    commit = run("rev-parse", "HEAD").stdout.strip()
    (repository / "README.md").write_text("changed on this machine after the release\n")
    (repository / "runs.log").write_text("a record of a local run: not of the release\n")
    return repository, commit


def prepared(tmp_path, method, **more):
    public = public_record(tmp_path / "public" / "look")
    return transfer_round.prepare(
        method=method,
        workspace=tmp_path / "workspaces" / f"dev-{method}-actor",
        session_dir=tmp_path / "host_only" / "dev" / method,
        session=method,
        language=LANGUAGE,
        limits=LIMITS,
        api_text="# Public tools of a program\n",
        tool_names=("get_observation",),
        observation_from=public,
        runs=5,
        allowance_tokens=1_000_000,
        repair_sessions=1,
        plan="bowl-on-plate-collection",
        **more,
    )


def friday_material(tmp_path):
    package, examples = tmp_path / "registered", tmp_path / "handed" / "actor_out"
    package.mkdir(parents=True)
    for name, text in (("README.md", "what a task provides\n"), ("code.py", "def shared():\n    return 1\n"), ("skill_model.json", "{}\n"), ("package.json", "{}\n"), ("registration.json", '{"host": "only"}\n')):
        (package / name).write_text(text)
    for task in ("drawer", "bottle"):
        (examples / "tasks" / task).mkdir(parents=True)
        for name in transfer_round.FRIDAY_OUT:
            (examples / "tasks" / task / name).write_text(f"# {task} {name}\n")
    (examples / "lessons.md").write_text("what was learned\n")
    (examples / "package").mkdir()
    (examples / "package" / "code.py").write_text("an unregistered copy\n")
    return {
        "package_dir": package,
        "package": {"files": ["code.py"], "from_session": "0025", "label": "shared-18-0025", "manifest_sha256": "a" * 64, "name": "n", "shared": True},
        "examples": examples,
        "example_tasks": {"drawer": "Open the middle layer of the drawer", "bottle": "Put the wine bottle on the top of the drawer"},
        "guides": {"skill_guide": "# skill guide\n", "monitor_guide": "# monitor guide\n"},
        "perception": "The monitors of an episode may make 450 perception requests in all.",
    }


def test_aspires_workspace_holds_the_tracked_files_of_the_commit_not_the_working_tree(tmp_path):
    repository, commit = release(tmp_path)
    told = prepared(tmp_path, "aspire", aspire={"repository": repository, "commit": commit})

    workspace = tmp_path / "workspaces" / "dev-aspire-actor"
    assert (workspace / "release" / "README.md").read_text() == "the release\n"  # as published, not as changed here
    assert (workspace / "release" / "examples" / "one.py").is_file() and not (workspace / "release" / "runs.log").exists()
    assert told["release"]["commit"] == commit and told["release"]["files"] == 2
    assert told["hands_over"] == ["program.py"] and told["monitor_required"] is False and told["skill_model"] is False and "package" not in told
    assert sorted(path.name for path in workspace.iterdir()) == ["api.md", "observation", "out", "release", "task.md"]
    assert list((workspace / "out").iterdir()) == []
    assert told["session_prompts"] == {"system": transfer_round.SYSTEM["aspire"], "prompt": transfer_round.PROMPT}


def test_fridays_workspace_holds_the_registered_package_the_frozen_examples_and_the_guides(tmp_path):
    told = prepared(tmp_path, "friday", friday=friday_material(tmp_path))

    workspace = tmp_path / "workspaces" / "dev-friday-actor"
    assert sorted(path.name for path in workspace.iterdir()) == ["api.md", "examples", "monitor_guide.md", "observation", "out", "package", "skill_guide.md", "task.md"]
    assert sorted(path.name for path in (workspace / "package").iterdir()) == ["README.md", "code.py", "package.json", "skill_model.json"]  # not the host's registration
    assert (workspace / "examples" / "tasks" / "drawer" / "monitor.py").read_text() == "# drawer monitor.py\n"
    assert (workspace / "examples" / "lessons.md").is_file() and not (workspace / "examples" / "package").exists()
    assert told["package"]["label"] == "shared-18-0025" and told["package"]["shared"] is True  # a task's part may not replace a function of it
    assert told["hands_over"] == list(transfer_round.FRIDAY_OUT) and told["monitor_required"] is True and told["skill_model"] is True
    record = json.loads((tmp_path / "host_only" / "dev" / "friday" / "handover.json").read_text())
    assert record["files"] == told["files"] and all(len(entry["sha256"]) == 64 for entry in record["files"])
    assert {entry["path"] for entry in record["files"]} >= {"task.md", "api.md", "package/code.py", "observation/agentview.png"}


def test_the_two_workspaces_share_the_common_text_the_tools_and_the_look_to_the_byte(tmp_path):
    repository, commit = release(tmp_path)
    one = {entry["path"]: entry["sha256"] for entry in prepared(tmp_path / "a", "friday", friday=friday_material(tmp_path / "a"))["files"]}
    other = {entry["path"]: entry["sha256"] for entry in prepared(tmp_path / "b", "aspire", aspire={"repository": repository, "commit": commit})["files"]}

    same = ["api.md", *(f"observation/{name}" for name in ("observation.md", "agentview.png", "robot0_eye_in_hand.png", "heightmap.csv", "heightmap.png", "robot_state.json"))]
    assert all(one[name] == other[name] for name in same)
    texts = [(tmp_path / side / "workspaces" / f"dev-{method}-actor" / "task.md").read_text() for side, method in (("a", "friday"), ("b", "aspire"))]
    shared = common(observation=["observation.md", "agentview.png", "robot0_eye_in_hand.png", "heightmap.csv", "heightmap.png", "robot_state.json"])
    assert shared in texts[0] and shared in texts[1]


def test_a_session_that_corrects_a_refused_hand_over_gets_its_files_back_and_the_refusals_and_nothing_else(tmp_path):
    repository, commit = release(tmp_path)
    before = tmp_path / "before"
    before.mkdir()
    (before / "program.py").write_text("result = undefined_name\n")
    told = prepared(tmp_path, "aspire", aspire={"repository": repository, "commit": commit}, refusals=["program.py: reads `undefined_name`, which nothing gives"], previous_out=before)

    workspace = tmp_path / "workspaces" / "dev-aspire-actor"
    assert (workspace / "out" / "program.py").read_text() == "result = undefined_name\n"
    task = (workspace / "task.md").read_text()
    assert "## What the static check refused" in task and "reads `undefined_name`" in task and "nothing of it was run" in task
    assert told["refusals_told"] == ["program.py: reads `undefined_name`, which nothing gives"] and told["out_seeded"] == ["program.py"]
    with pytest.raises(ValueError, match="is given that hand-over"):
        prepared(tmp_path / "again", "aspire", aspire={"repository": repository, "commit": commit}, refusals=["x"])


# ------------------------------------------------------------------------------- the plan and the freeze
def test_the_task_of_the_pilot_is_a_plan_from_the_benchmarks_saved_starts():
    plan = plans()["bowl-on-plate-collection"]

    assert (plan.suite, plan.task_id, plan.task_name, plan.init_mode) == ("libero_goal_swap", 8, "put_the_bowl_on_the_plate", "saved")
    assert plan.purpose == "development_collection" and plan.program.name == "look_only.py" and not plan.monitored and not plan.planned
    assert hashlib.sha256(plan.program.read_bytes()).hexdigest() == plan.program_sha256


def test_a_hand_over_is_frozen_before_it_has_run_from_its_plan_and_a_check_runs_that_bundle(tmp_path):
    stage = Stage(tmp_path)
    plan = _handed_over_with_monitor(stage)
    asked = []

    def bundle_of(asked_plan):
        asked.append(asked_plan)
        return "c" * 64

    frozen = development.freeze_bundle(stage.where, session="0001", episode=None, by="Agent B", note="before any run", label="pilot-19", bundle_hash_of=bundle_of, plan=plan)

    assert frozen["frozen_before_any_run"] is True and frozen["episode"] is None and frozen["bundle_hash"] == "c" * 64 and asked == [plan]
    assert frozen["program_sha256"] == plan.program_sha256 and frozen["monitor_source_sha256"] == plan.monitor_source_sha256
    assert not (stage.where.host_only / plan.name).exists()  # nothing ran, nothing is on record of a run
    check = development.check_plan(stage.where, seed=7, name="check-7", seed_plan=_seed_plan(stage), label="pilot-19")
    assert check.purpose == "frozen_check" and check.seed == 7 and check.expected_bundle_hash == "c" * 64
    assert "before any run" in check.note
    with pytest.raises(FileExistsError):  # frozen once
        development.freeze_bundle(stage.where, session="0001", episode=None, by="Agent B", note="again", label="pilot-19", bundle_hash_of=bundle_of, plan=plan)


def test_nothing_is_frozen_before_a_run_without_the_plan_of_the_hand_over_or_from_another_plan(tmp_path):
    import dataclasses

    stage = Stage(tmp_path)
    plan = _handed_over_with_monitor(stage)

    with pytest.raises(ValueError, match="none is given"):
        development.freeze_bundle(stage.where, session="0001", episode=None, by="b", note="n", label="pilot-19")
    with pytest.raises(ValueError, match="not of what the session handed over"):
        development.freeze_bundle(
            stage.where, session="0001", episode=None, by="b", note="n", label="pilot-19", bundle_hash_of=lambda _plan: "c" * 64,
            plan=dataclasses.replace(plan, program_sha256="1" * 64),
        )
    assert not (stage.where.host_only / "dev" / "frozen-pilot-19.json").exists()


def test_a_freeze_from_an_episode_is_what_it_was(tmp_path):
    stage = Stage(tmp_path)
    plan = _handed_over_with_monitor(stage)
    _episode_on_record(stage, plan)

    frozen = development.freeze_bundle(stage.where, session="0001", episode="drawer-dev-0004", by="Agent A", note="n")

    assert frozen["episode"] == "drawer-dev-0004" and frozen["bundle_hash"] == "b" * 64 and "frozen_before_any_run" not in frozen


# ------------------------------------------------------------------------------- a second preparation (framework 0.29.0)
# The user's instruction of 2026-11-25 (PROJECT.md D69): "Give both methods one matched preparation opportunity, then
# freeze. ... Give the actors the same task and handling requirements, equivalent access to public development evidence
# and tools, and the same preparation allowance. Each method may use its own prior materials."
def released(tmp_path):
    repository, commit = release(tmp_path)[:2]
    return {"repository": repository, "commit": commit}


def second_material(tmp_path, monkeypatch, method):
    """Three looks, the method's earlier hand-over, and the public records of two of its runs (digests stubbed)."""
    from friday_agent import evidence

    def digests(directory, sources, **_):
        for name in sources:
            (directory / f"{name}.json").write_text(json.dumps({"episode": name}))
        (directory / "index.md").write_text("".join(f"- {name}\n" for name in sources))
        return list(sources)

    monkeypatch.setattr(evidence, "write_digests", digests)
    previous = tmp_path / "earlier" / method / "actor_out"
    previous.mkdir(parents=True)
    for name in (transfer_round.FRIDAY_OUT if method == "friday" else transfer_round.ASPIRE_OUT):
        (previous / name).write_text(f"# what {method} ran before: {name}\n")
    return {
        "looks": {f"look-{index}": public_record(tmp_path / "public" / f"look-{index}-{method}") for index in (1, 2, 3)},
        "previous": previous,
        "evidence": {"r19-1": tmp_path / "public" / "run-1", "r19-2": tmp_path / "public" / "run-2"},
        "feedback": {"r19-1": True, "r19-2": False},
    }


def test_a_second_preparation_tells_both_methods_the_same_and_gives_each_its_own_earlier_hand_over(tmp_path, monkeypatch):
    friday = prepared(tmp_path / "f", "friday", friday=friday_material(tmp_path / "f"), second=second_material(tmp_path / "f", monkeypatch, "friday"))
    aspire = prepared(tmp_path / "a", "aspire", aspire=released(tmp_path / "a"), second=second_material(tmp_path / "a", monkeypatch, "aspire"))
    texts = {}
    for told in (friday, aspire):
        work = Path(told["workspace"])
        text = (work / "task.md").read_text()
        texts[told["method"]] = text
        assert text.startswith("# A second preparation of a task") and "has not been run" not in text
        # The same looks, each a reset alone; the method's own earlier hand-over, also in out for it to change.
        assert sorted(path.name for path in (work / "observation").iterdir()) == ["look-1", "look-2", "look-3"]
        assert all((work / "observation" / name / "observation.md").is_file() for name in ("look-1", "look-2", "look-3"))
        handed = transfer_round.FRIDAY_OUT if told["method"] == "friday" else transfer_round.ASPIRE_OUT
        assert sorted(path.name for path in (work / "previous").iterdir()) == sorted(handed) == told["out_seeded"]
        assert (work / "out" / "program.py").read_text() == (work / "previous" / "program.py").read_text()
        # The digests of its own runs and what an actor is told of an episode besides its record.
        assert sorted(path.name for path in (work / "evidence").iterdir()) == ["index.md", "r19-1.json", "r19-2.json"]
        assert (work / "feedback.md").read_text().splitlines()[2:] == [
            "- Run r19-1: at its end the task was completed.",
            "- Run r19-2: at its end the task was not completed.",
        ]
        record = json.loads((tmp_path / told["method"][0] / "host_only" / "dev" / told["method"] / "handover.json").read_text())
        assert record["scope"] == "second_preparation_after_the_methods_earlier_hand_over_ran"
        assert [entry["text"] for entry in record["requirements"]] == [*transfer_round.REQUIREMENTS, *transfer_round.REQUIREMENTS_SECOND]
        assert record["session_prompts"]["system"] == transfer_round.SYSTEM_SECOND[told["method"]] and record["looks"] == ["look-1", "look-2", "look-3"]
    # What is told alike is told in the same words: everything before each method's own material.
    cut = "## What you are given"
    assert texts["friday"].split(cut)[0] == texts["aspire"].split(cut)[0]
    assert "The primary outcome requires the bowl to end on the plate, released and stable" in texts["aspire"]
    assert "A later grasp cannot erase a knock that occurred before the grasp." in texts["friday"]


def test_the_text_of_a_second_preparation_names_no_condition_no_remedy_and_no_value_of_the_evaluation():
    text = transfer_round.second_text(
        language=LANGUAGE, limits=LIMITS, looks={"look-1": ["observation.md"], "look-2": ["observation.md"]}, earlier_runs=["r19-1"], runs=15, allowance_tokens=1_000_000, repair_sessions=1
    )

    for word in ("Clear", "Bypass", "Clearance", "clearance", "bypass", "15°", "15 degrees", "obstacle", "in the way of the", "relocate the bottle", "expected"):
        assert word not in text, word
    assert "once from each of 15 starts" in " ".join(text.split()) and "Which grasp, which route" in text


def test_a_correcting_session_of_a_second_preparation_keeps_the_earlier_hand_over_apart_from_the_refused_one(tmp_path, monkeypatch):
    refused = tmp_path / "refused"
    refused.mkdir()
    (refused / "program.py").write_text("# what the static check refused\n")
    told = prepared(tmp_path, "aspire", aspire=released(tmp_path), second=second_material(tmp_path, monkeypatch, "aspire"), refusals=["program.py reads a name nothing gives"], previous_out=refused)
    work = Path(told["workspace"])

    assert (work / "out" / "program.py").read_text() == "# what the static check refused\n"
    assert (work / "previous" / "program.py").read_text().startswith("# what aspire ran before")
    assert "## What the static check refused" in (work / "task.md").read_text()
