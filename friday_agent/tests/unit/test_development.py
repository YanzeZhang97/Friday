"""The development cycle's driver, with a stand-in for the client: no model is called by these tests.

What is tested is what the driver itself decides: what an actor is handed and
what it is not, what is taken from its workspace, how the host tells that an
image reached the session, and how what the actor wrote becomes the plan of
the next episode.
"""

from __future__ import annotations

import base64
import hashlib
import dataclasses
import json
import os
import shutil
import stat
from pathlib import Path

import pytest

from friday_agent import development
from friday_agent.campaign import load_campaign
from friday_agent.development import (
    LEARNING_RECORDS,
    ACTOR_SYSTEM,
    delivery_report,
    handed_starts,
    image_reads,
    prepare_workspace,
    revision_plan,
    run_actor,
    take_output,
    task_text,
)
from friday_agent.ledger import UsageLedger
from friday_agent.libero_episode import HOST_ONLY_KEYS, EpisodePlan
from friday_agent.rehearsal import places
from friday_agent.roles import FILE_TOOLS, RoleHome
from support import permissive_umask, valid_spec
from test_trajectory import PROGRAM, write_record

CAMPAIGN = load_campaign(Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
FAKE = Path(__file__).resolve().parents[1] / "fake_client.py"
MODEL = "claude-opus-5-5"
LANGUAGE = "Open the thing"
LIMITS = {"step_budget": 2000, "settle_steps": 10, "wall_clock_s": 1800.0}
KEY = b"the key of the host"
INIT = {"type": "system", "subtype": "init", "model": MODEL, "tools": list(FILE_TOOLS), "mcp_servers": [], "plugins": []}
USAGE = {"inputTokens": 100, "cacheCreationInputTokens": 20, "outputTokens": 30, "cacheReadInputTokens": 1000}
RESULT = {"type": "result", "subtype": "success", "is_error": False, "result": "done", "modelUsage": {MODEL: USAGE}}
REVISED = "moved = move_to_joints([0.1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])\nresult = {'moved': moved.ok}\n"
KEYFRAME = "episodes/0001/media/keyframes/000008-after-move-to-pose/agentview.png"


class Stage:
    """A run root with one finished episode on record, a configuration directory and the stand-in client."""

    def __init__(self, tmp_path: Path) -> None:
        client = tmp_path / "client"
        (client / "bin").mkdir(parents=True)
        shutil.copy(FAKE, client / "bin" / "claude")
        self.where = places(tmp_path / "run", tmp_path / "config", tmp_path / "cycle" / "ledger.jsonl")
        for directory in (self.where.config, self.where.host_only, self.where.workspaces):
            directory.mkdir(parents=True, exist_ok=True)
        self.record = write_record(self.where.public / "drawer-collection")
        self.home = RoleHome(client_dir=client, client_name="claude", config_dir=self.where.config, host_dir=self.where.host_only)
        # What only the host knows of the episode: none of it may reach a workspace.
        hidden = self.where.host_only / "drawer-collection"
        hidden.mkdir()
        (hidden / "evaluation.json").write_text('{"task_success": false, "declared_done": false}')
        (self.where.host_only / "motion_reference.json").write_text('{"joint": "a_joint_only_the_host_names", "epsilon_q": 0.002}')

    def prepare(self, session="0001", **options):
        options.setdefault("check_key", KEY)
        return prepare_workspace(
            self.where,
            session=session,
            language=LANGUAGE,
            api_text="# Public tools of a program\n\n## move_to_pose(target_pose, tolerance=0.01, max_steps=120)\n",
            episodes={"0001": (self.record, PROGRAM)},
            limits=LIMITS,
            **options,
        )

    def ledger(self, *, window=True) -> UsageLedger:
        ledger = UsageLedger.open(self.where.ledger, campaign=CAMPAIGN)
        if window and not ledger.development_clock_amended:
            ledger.start_development_clock("first development reset: plan drawer-collection")
            ledger.amend_development_clock(by="user", note="test")
            ledger.declare_interfaces_ready(by="Agent A", note="test", interfaces=("export",), framework_version="0.4.0")
        return ledger

    def play(self, *steps) -> None:
        scenario = {"sessions": [{"when": "actor of Friday", "steps": [{"event": INIT}, *steps, {"event": RESULT}]}]}
        (self.where.config / "scenario.json").write_text(json.dumps(scenario))

    def texts(self, workspace: Path) -> dict[str, str]:
        found = {}
        for path in sorted(workspace.rglob("*")):
            if path.is_file() and path.suffix != ".png":
                found[str(path.relative_to(workspace))] = path.read_text()
        return found


def _write(path: str, text: str) -> dict:
    return {"write": {"path": path, "text": text}}


def _read_events(tool_id: str, path: str, *, image: bool = True) -> list[dict]:
    """The two events of a Read of ``path`` in the client's stream: the request and what came back."""
    content = (
        [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": base64.b64encode(b"png" * 40).decode()}}]
        if image
        else "File does not exist."
    )
    return [
        {"event": {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": tool_id, "name": "Read", "input": {"file_path": path}}]}}},
        {"event": {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": tool_id, "content": content}]}}},
    ]


# ------------------------------------------------------------------------- what an actor is handed
def test_the_workspace_holds_the_task_the_tools_the_guide_and_the_exported_episode(tmp_path):
    stage = Stage(tmp_path)

    handed = stage.prepare()

    workspace = handed.workspace
    assert workspace == stage.where.workspaces / "dev-0001-actor"
    assert sorted(path.name for path in workspace.iterdir()) == ["api.md", "episodes", "monitor_guide.md", "out", "task.md"]
    assert list((workspace / "out").iterdir()) == []
    episode = workspace / "episodes" / "0001"
    for name in ("README.md", "INDEX.md", "source/program.py", "trace/events.jsonl", "episode/steps.csv"):
        assert (episode / name).is_file(), name
    assert (workspace / KEYFRAME).is_file() and (episode / "source/program.py").read_text() == PROGRAM
    task = (workspace / "task.md").read_text()
    assert LANGUAGE in task and "episodes/0001" in task and "/work/out" in task


def test_nothing_of_the_hosts_side_is_in_the_workspace(tmp_path):
    stage = Stage(tmp_path)

    workspace = stage.prepare().workspace

    for name, text in stage.texts(workspace).items():
        for key in sorted(HOST_ONLY_KEYS - {"seed", "info", "done", "joints"}):
            assert f'"{key}"' not in text, (name, key)
        for word in ("task_success", "a_joint_only_the_host_names", "epsilon_q", "motion_reference", "host_only", str(tmp_path)):
            assert word not in text, (name, word)
    assert not [path for path in workspace.rglob("*") if path.is_symlink()]


def test_the_check_codes_are_the_hosts_and_the_manifest_names_every_file_that_was_handed(tmp_path):
    stage = Stage(tmp_path)

    with permissive_umask():
        handed = stage.prepare()

    assert set(handed.codes) == {str(path.relative_to(handed.workspace)) for path in handed.workspace.rglob("*.png")}
    for name, text in stage.texts(handed.workspace).items():
        assert not [code for code in handed.codes.values() if code in text], name
    directory = stage.where.host_only / "dev" / "0001"
    manifest = json.loads((directory / "handover.json").read_text())
    files = {entry["path"]: entry["sha256"] for entry in manifest["files"]}
    on_disk = {str(path.relative_to(handed.workspace)) for path in handed.workspace.rglob("*") if path.is_file()}
    assert set(files) == on_disk and files["task.md"] == hashlib.sha256((handed.workspace / "task.md").read_bytes()).hexdigest()
    assert json.loads((directory / "check_codes.json").read_text()) == handed.codes
    for name in ("handover.json", "check_codes.json"):
        assert stat.S_IMODE(os.stat(directory / name).st_mode) == 0o600
    assert manifest["session"] == "0001" and manifest["episodes"] == ["0001"] and manifest["feedback"] == []


def test_a_session_is_prepared_once(tmp_path):
    stage = Stage(tmp_path)
    stage.prepare()

    with pytest.raises(FileExistsError):
        stage.prepare()


def test_the_task_says_what_to_hand_over_and_not_what_the_operator_found():
    text = task_text(language=LANGUAGE, episodes=("0001",), limits=LIMITS, previous=False, feedback=())

    for name in ("analysis.md", "program.py", "changes.md", "check code", "monitor.py"):
        assert name in text
    assert "2000 control steps" in text and "30 minutes" in text
    assert "not told whether" in text
    # The operator read the first episode before any actor did; nothing of that reading is in the task.
    for word in ("wrist", "timeout", "max_steps", "tolerance", "rad/s", "waypoint", "interpolat", "handle", "joint 7"):
        assert word not in text.lower(), word


def test_a_later_session_is_handed_its_own_earlier_work_and_the_feedback_that_was_released(tmp_path):
    stage = Stage(tmp_path)
    earlier = tmp_path / "earlier-out"
    earlier.mkdir()
    (earlier / "analysis.md").write_text("what I read in episode 0001")
    (earlier / "link").symlink_to(stage.where.host_only / "motion_reference.json")

    handed = stage.prepare(session="0002", previous_out=earlier, feedback=("Episode 0041: at its end the task was completed.",))

    workspace = handed.workspace
    assert (workspace / "previous" / "analysis.md").read_text() == "what I read in episode 0001"
    assert not (workspace / "previous" / "link").exists()  # a link is never copied
    assert "Episode 0041: at its end the task was completed." in (workspace / "feedback.md").read_text()
    task = (workspace / "task.md").read_text()
    assert "previous/" in task and "feedback.md" in task
    manifest = json.loads((stage.where.host_only / "dev" / "0002" / "handover.json").read_text())
    assert manifest["feedback"] == ["Episode 0041: at its end the task was completed."]


# --------------------------------------------------------------------------- the actor's session
def test_the_actor_session_opens_the_development_window_and_its_work_is_taken_by_the_host(tmp_path):
    stage = Stage(tmp_path)
    handed = stage.prepare()
    code = handed.codes[KEYFRAME]
    stage.play(
        *_read_events("toolu_1", f"/work/{KEYFRAME}"),
        _write("/work/out/program.py", REVISED),
        _write("/work/out/analysis.md", f"| {KEYFRAME} | {code} | step 50 | call 4 | the arm stopped short |"),
        _write("/work/out/changes.md", "one change"),
    )
    ledger = stage.ledger()

    told = run_actor(stage.where, CAMPAIGN, session="0001", ledger=ledger, home=stage.home)

    assert told["status"] == "ok" and ledger.development_window_started_at is not None
    assert told["window"]["started_at"] == ledger.development_window_started_at
    assert [entry["path"] for entry in told["handed_over"]] == ["analysis.md", "changes.md", "program.py"]
    kept = stage.where.host_only / "dev" / "0001" / "actor_out"
    assert (kept / "program.py").read_text() == REVISED
    assert told["handed_over"][2]["sha256"] == hashlib.sha256(REVISED.encode()).hexdigest()
    assert told["images"] == {
        "read": 1,
        "delivered": 1,
        "not_delivered": [],
        "codes_quoted": 1,
        "quoted_and_delivered": [KEYFRAME],
        "quoted_but_not_read": [],
    }
    assert json.loads((stage.where.host_only / "dev" / "0001" / "session.json").read_text())["status"] == "ok"
    assert ledger.spent_tokens == 150


def test_an_actor_session_is_not_started_before_the_interfaces_were_declared_ready(tmp_path):
    stage = Stage(tmp_path)
    stage.prepare()
    stage.play()
    ledger = UsageLedger.open(stage.where.ledger, campaign=CAMPAIGN)
    ledger.start_development_clock("first development reset: plan drawer-collection")
    ledger.amend_development_clock(by="user", note="test")

    told = run_actor(stage.where, CAMPAIGN, session="0001", ledger=ledger, home=stage.home)

    assert told["status"] == "not_started" and told["reasons"] == ["ledger:development_interfaces_not_declared_ready"]
    assert ledger.development_window_started_at is None and ledger.spent_tokens == 0


def test_an_actor_session_of_a_registered_diagnostic_is_charged_to_the_reserve_and_its_record_says_so(tmp_path):
    # The user's decision of 2026-11-28 (PROJECT.md D80): the launcher of an Actor session names the registered
    # conditional diagnostic the session belongs to, so that its charge is drawn from the diagnostic reserve and not
    # from formal work. A session that names none is formal work, as before, and its record holds no such key.
    stage = Stage(tmp_path)
    stage.prepare()
    stage.play(_write("/work/out/program.py", REVISED))
    ledger = stage.ledger()
    ledger.register_diagnostic("ablation", trigger="t", question="q", allowance_tokens=1_000_000, by="operator", note="n")
    ledger.record_diagnostic_trigger("ablation", evidence="the host's record of the locked target", by="operator")
    formal_before = ledger.formal_spent_tokens

    told = run_actor(stage.where, CAMPAIGN, session="0001", ledger=ledger, home=stage.home, diagnostic="ablation")

    assert told["status"] == "ok" and told["diagnostic"] == "ablation"
    assert ledger.formal_spent_tokens == formal_before and ledger.spent_tokens > 0
    assert ledger.diagnostic_spent_tokens == ledger.spent_tokens == ledger.diagnostics["ablation"]["spent_tokens"]
    assert json.loads((stage.where.host_only / "dev" / "0001" / "session.json").read_text())["diagnostic"] == "ablation"


def test_an_actor_session_of_a_diagnostic_whose_trigger_is_not_on_record_is_not_started(tmp_path):
    stage = Stage(tmp_path)
    stage.prepare()
    stage.play(_write("/work/out/program.py", REVISED))
    ledger = stage.ledger()
    ledger.register_diagnostic("ablation", trigger="t", question="q", allowance_tokens=1_000_000, by="operator", note="n")

    told = run_actor(stage.where, CAMPAIGN, session="0001", ledger=ledger, home=stage.home, diagnostic="ablation")

    assert told["status"] == "not_started" and any("diagnostic_trigger_not_recorded:ablation" in reason for reason in told["reasons"])
    assert told["diagnostic"] == "ablation" and ledger.spent_tokens == 0


def test_a_formal_actor_session_keeps_its_record_as_it_was(tmp_path):
    stage = Stage(tmp_path)
    stage.prepare()
    stage.play(_write("/work/out/program.py", REVISED))
    ledger = stage.ledger()

    told = run_actor(stage.where, CAMPAIGN, session="0001", ledger=ledger, home=stage.home)

    assert told["status"] == "ok" and "diagnostic" not in told
    assert ledger.formal_spent_tokens == ledger.spent_tokens > 0 and ledger.diagnostic_spent_tokens == 0


def test_the_actor_command_takes_the_name_of_a_diagnostic(tmp_path, monkeypatch, capsys):
    from friday_agent import development

    stage = Stage(tmp_path)
    stage.prepare()
    stage.ledger()
    seen = {}

    def fake(where, campaign, **options):
        seen.update(options)
        return {"session": options["session"], "status": "ok"}

    monkeypatch.setattr(development, "run_actor", fake)
    arguments = ["actor", "--run-root", str(tmp_path / "run"), "--config-dir", str(tmp_path / "config"), "--ledger", str(tmp_path / "cycle" / "ledger.jsonl"), "--session", "0001"]

    assert development.main([*arguments, "--diagnostic", "ablation"]) == 0 and seen["diagnostic"] == "ablation"
    assert development.main(arguments) == 0 and seen["diagnostic"] is None


# ------------------------------------------------------------------- did an image reach the session
def test_an_image_counts_as_delivered_when_the_read_returned_an_image_block(tmp_path):
    stream = tmp_path / "stream.jsonl"
    events = [step["event"] for step in (*_read_events("a", "/work/x/one.png"), *_read_events("b", "/work/x/two.png", image=False))]
    events.append({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "c", "name": "Read", "input": {"file_path": "/work/task.md"}}]}})
    stream.write_text("".join(json.dumps(event) + "\n" for event in events) + "not json\n")

    reads = image_reads(stream)

    assert [(read["path"], read["delivered"]) for read in reads] == [("x/one.png", True), ("x/two.png", False)]
    assert reads[0]["media_type"] == "image/png" and reads[0]["bytes"] == 120


def test_a_read_that_returned_words_about_the_file_is_not_a_delivered_image(tmp_path):
    stream = tmp_path / "stream.jsonl"
    words = [{"type": "text", "text": "This image could not be shown."}]
    events = [
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "a", "name": "Read", "input": {"file_path": "/work/x/one.png"}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "a", "content": words}]}},
    ]
    stream.write_text("".join(json.dumps(event) + "\n" for event in events))

    assert [(read["path"], read["delivered"]) for read in image_reads(stream)] == [("x/one.png", False)]


def test_a_code_proves_an_image_only_when_that_image_was_delivered(tmp_path):
    codes = {"a/one.png": "BCDF", "a/two.png": "GHJK", "a/three.png": "LMNP"}
    reads = [{"path": "a/one.png", "delivered": True}, {"path": "a/three.png", "delivered": False}]

    report = delivery_report(reads, codes, {"analysis.md": "one.png BCDF; two.png GHJK; three.png LMNP"})

    assert report["read"] == 2 and report["delivered"] == 1 and report["not_delivered"] == ["a/three.png"]
    assert report["codes_quoted"] == 3 and report["quoted_and_delivered"] == ["a/one.png"]
    assert report["quoted_but_not_read"] == ["a/two.png"]


# -------------------------------------------------------------------------- what is taken back
def test_only_the_actors_own_regular_files_are_taken(tmp_path):
    stage = Stage(tmp_path)
    workspace = stage.prepare().workspace
    (workspace / "out" / "program.py").write_text(REVISED)
    (workspace / "out" / "stolen").symlink_to(stage.where.host_only / "motion_reference.json")
    (workspace / "out" / "big.bin").write_bytes(b"x" * 2_000_000)

    with permissive_umask():
        taken = take_output(stage.where, "0001")

    kept = stage.where.host_only / "dev" / "0001" / "actor_out"
    assert [entry["path"] for entry in taken] == ["program.py"] and sorted(path.name for path in kept.iterdir()) == ["program.py"]
    assert stat.S_IMODE(os.stat(kept / "program.py").st_mode) == 0o600


def test_a_handed_over_file_may_be_as_large_as_a_source_of_a_package_and_what_is_left_out_is_told(tmp_path):
    """Framework 0.21.1 (PROJECT.md D62, item 2: generic fixes of the harness, versioned apart). Session 0020 handed over a
    package source of 201,083 bytes; the copy left out every file over 200,000 bytes without a word, and the package was
    refused for a file it had. A file is now taken up to the size a source of a package may have, and a file left out
    for its size is named with its size, so that the host sees it."""
    from friday_agent.development import left_out_for_size
    from friday_agent.rehearsal import MAX_FILE_BYTES
    from friday_agent.skill_package import MAX_SOURCE_BYTES

    assert MAX_FILE_BYTES == MAX_SOURCE_BYTES
    stage = Stage(tmp_path)
    workspace = stage.prepare().workspace
    (workspace / "out" / "package").mkdir(parents=True, exist_ok=True)
    (workspace / "out" / "package" / "skill.py").write_text("# x\n" * 70_000)  # 280,000 bytes: within a source's size
    (workspace / "out" / "huge.txt").write_bytes(b"y" * (MAX_SOURCE_BYTES + 1))

    with permissive_umask():
        taken = take_output(stage.where, "0001")

    assert "package/skill.py" in [entry["path"] for entry in taken]
    assert left_out_for_size(workspace / "out") == [{"path": "huge.txt", "bytes": MAX_SOURCE_BYTES + 1, "limit_bytes": MAX_FILE_BYTES}]


# ----------------------------------------------------------------------- the plan of the next episode
def _seed_plan(stage) -> EpisodePlan:
    return EpisodePlan(
        name="drawer-collection",
        purpose="development_collection",
        suite="libero_goal_swap",
        task_id=0,
        task_name="open_the_middle_drawer_of_the_cabinet",
        init_mode="seeded",
        seed=1,
        program=stage.where.root / "seed.py",
        program_sha256="0" * 64,
        step_budget=2000,
        wall_clock_s=1800.0,
    )


def test_the_next_episode_runs_the_hosts_copy_of_what_the_actor_wrote(tmp_path):
    stage = Stage(tmp_path)
    workspace = stage.prepare().workspace
    (workspace / "out" / "program.py").write_text(REVISED)
    take_output(stage.where, "0001")
    (workspace / "out" / "program.py").write_text("changed after it was taken")

    plan = revision_plan(stage.where, session="0001", name="drawer-dev-0002", seed_plan=_seed_plan(stage))

    assert plan.purpose == "development_revision" and plan.name == "drawer-dev-0002" and not plan.monitored
    assert plan.program == stage.where.host_only / "dev" / "0001" / "actor_out" / "program.py"
    assert plan.program_sha256 == hashlib.sha256(REVISED.encode()).hexdigest()
    assert (plan.suite, plan.task_id, plan.init_mode, plan.seed, plan.step_budget, plan.wall_clock_s) == (
        "libero_goal_swap", 0, "seeded", 1, 2000, 1800.0,
    )


def _handed_two_starts(stage):
    """Session 0001 is handed the record of the stage (seed 1) and a record of another start (seed 2)."""
    import test_replay

    other = test_replay.write_record(stage.where.public / "check-of-another-start")
    for record, seed in (("drawer-collection", 1), ("check-of-another-start", 2), ("kept-for-validation", 4)):
        (stage.where.host_only / record).mkdir(exist_ok=True)
        (stage.where.host_only / record / "summary.json").write_text(json.dumps({"plan": {"seed": seed}}))
    handed = prepare_workspace(
        stage.where,
        session="0001",
        language=LANGUAGE,
        api_text="# Public tools of a program\n",
        episodes={"0001": (stage.record, PROGRAM), "0002": (other, PROGRAM)},
        limits=LIMITS,
        check_key=KEY,
    )
    (handed.workspace / "out" / "program.py").write_text(REVISED)
    take_output(stage.where, "0001")


def test_a_development_episode_can_start_from_another_start_whose_record_the_actor_was_handed(tmp_path):
    """The user's instruction of 2026-11-14, about 17:30 CST, item 3: the handed starts are development cases."""
    stage = Stage(tmp_path)
    _handed_two_starts(stage)

    assert handed_starts(stage.where, "0001") == {1: ["drawer-collection"], 2: ["check-of-another-start"]}
    plan = revision_plan(stage.where, session="0001", name="drawer-dev-0006", seed_plan=_seed_plan(stage), seed=2)

    assert plan.seed == 2 and plan.purpose == "development_revision" and plan.init_mode == "seeded"
    assert "from the start of seed 2 (handed to that session as check-of-another-start)" in plan.note
    same = revision_plan(stage.where, session="0001", name="drawer-dev-0006", seed_plan=_seed_plan(stage), seed=1)
    default = revision_plan(stage.where, session="0001", name="drawer-dev-0006", seed_plan=_seed_plan(stage))
    assert same == default and default.seed == 1 and "from the start of" not in default.note


@pytest.mark.parametrize("seed", [4, 3, 0, -1, 2.0, "2"])
def test_a_development_episode_never_starts_from_a_start_the_actor_was_not_handed(tmp_path, seed):
    """Seed 4 has a record of the host on file and was not handed: a start kept for validation stays one."""
    stage = Stage(tmp_path)
    _handed_two_starts(stage)

    with pytest.raises(ValueError, match="not a start whose record the actor of session 0001 was handed"):
        revision_plan(stage.where, session="0001", name="drawer-dev-0006", seed_plan=_seed_plan(stage), seed=seed)


def test_a_handed_record_without_a_summary_of_the_host_names_no_start(tmp_path):
    stage = Stage(tmp_path)
    stage.prepare()

    assert handed_starts(stage.where, "0001") == {}  # the stage's record has no summary: nothing is assumed of it
    for odd in ("2", None, 2.0, [2]):  # a summary that does not name its seed as an integer names no start either
        (stage.where.host_only / "drawer-collection" / "summary.json").write_text(json.dumps({"plan": {"seed": odd}}))
        assert handed_starts(stage.where, "0001") == {}
    (stage.where.host_only / "drawer-collection" / "summary.json").write_text("not json")
    assert handed_starts(stage.where, "0001") == {}


def test_a_monitor_runs_only_when_its_source_and_its_declaration_were_both_handed_over(tmp_path):
    stage = Stage(tmp_path)
    out = stage.prepare().workspace / "out"
    (out / "program.py").write_text(REVISED)
    (out / "monitor.py").write_text("def monitor(a, b, c, d):\n    return {}\n")
    take_output(stage.where, "0001")
    assert not revision_plan(stage.where, session="0001", name="drawer-dev-0002", seed_plan=_seed_plan(stage)).monitored

    (out / "monitor_spec.json").write_text(json.dumps(valid_spec().to_mapping()))
    shutil.rmtree(stage.where.host_only / "dev" / "0001" / "actor_out")
    take_output(stage.where, "0001")
    plan = revision_plan(stage.where, session="0001", name="drawer-dev-0002", seed_plan=_seed_plan(stage))

    assert plan.monitored and plan.monitor_spec.name == "monitor_spec.json"
    assert plan.monitor_source_sha256 == hashlib.sha256((out / "monitor.py").read_bytes()).hexdigest()


def test_without_a_program_there_is_no_next_episode(tmp_path):
    stage = Stage(tmp_path)
    stage.prepare()
    take_output(stage.where, "0001")

    with pytest.raises(ValueError, match="program.py"):
        revision_plan(stage.where, session="0001", name="drawer-dev-0002", seed_plan=_seed_plan(stage))


def test_what_is_released_of_an_evaluation_is_one_bit():
    evaluation = {
        "complete": True,
        "task_success": False,
        "success_first_native_step": 412,
        "success_at_some_step": True,
        "declared_done": False,
        "judgement": "missed_done",
    }

    told = development.end_of_episode_summary("0041", {**evaluation, "task_success": True})

    assert told == "Episode 0041: at its end the task was completed."
    assert development.end_of_episode_summary("0042", evaluation) == "Episode 0042: at its end the task was not" " completed."
    for word in ("412", "missed", "some_step", "first"):
        assert word not in told
    # An evaluation that is not complete releases nothing, not a guess.
    assert "no end-of-episode summary" in development.end_of_episode_summary("0003", {"complete": False, "task_success": None})


def test_the_system_prompt_names_the_role_and_nothing_of_the_host():
    assert "actor of Friday" in ACTOR_SYSTEM and "/work" in ACTOR_SYSTEM
    assert "host" not in ACTOR_SYSTEM.lower() and development.ACTOR_PROMPT.startswith("Read /work/task.md")


# ------------------------------------------------- a program is looked at before it costs an episode
TOOLS = ("move_to_joints", "move_to_pose", "get_robot_state", "segment_text", "libero.get_task_metadata")


def test_a_program_that_upstream_would_run_is_not_refused():
    program = (
        "import math\n"
        "meta = libero.get_task_metadata()\n"
        "state = get_robot_state()\n"
        "moved = move_to_joints([math.pi / 4.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])\n"
        "result = {'moved': moved.ok, 'task': meta['task_ref']}\n"
    )

    assert development.program_refusal(program, TOOLS) is None
    assert development.program_refusal(REVISED, TOOLS) is None


@pytest.mark.parametrize(
    ("program", "said"),
    [
        ("moved = move_to_joints([0.1)\n", "program rejected"),
        ("import os\nresult = os.getcwd()\n", "program rejected"),
        ("state = get_robot_state()\nresult = state.__class__\n", "program rejected"),
        ("import numpy as np\nresult = 1\n", "program rejected"),
        ("result = np.mean([1.0, 2.0])\n", "np"),
        ("def f(x):\n    return isinstance(x, float)\nresult = f(1.0)\n", "isinstance"),
        ("moved = move_to_point([0.1, 0.2, 0.3])\nresult = moved.ok\n", "move_to_point"),
        ("   \n", "empty"),
    ],
)
def test_a_program_that_cannot_run_is_refused_with_what_is_wrong_and_nothing_is_executed(program, said):
    told = development.program_refusal(program, TOOLS)

    assert told is not None and said in told


def test_looking_at_a_program_runs_none_of_it(tmp_path):
    marker = tmp_path / "ran"
    program = f"result = open({str(marker)!r}, 'w')\nwhile True:\n    pass\n"

    told = development.program_refusal(program, TOOLS)

    assert told is not None and "open" in told and not marker.exists()


def test_the_names_of_the_tools_are_part_of_what_the_host_records_of_a_hand_over(tmp_path):
    stage = Stage(tmp_path)

    stage.prepare(tool_names=TOOLS)

    manifest = json.loads((stage.where.host_only / "dev" / "0001" / "handover.json").read_text())
    assert manifest["tool_names"] == list(TOOLS)


# ------------------------------------------------- the continuation batch (framework 0.5.0, user 2026-11-13)
REQUIREMENT = (
    "Complete the requested task while avoiding unintended toppling, dropping, or damage to other objects. "
    "Controlled relocation is allowed when needed, provided objects are handled and placed stably."
)


def _required_task() -> str:
    return task_text(
        language=LANGUAGE, episodes=("0001", "0002"), limits=LIMITS, previous=True, feedback=("x",), monitor_required=True, requirements=(REQUIREMENT,)
    )


def test_a_session_can_require_a_monitor_and_still_leaves_unknown_as_a_judgement():
    text = _required_task()

    assert "`monitor.py` and `monitor_spec.json`: required" in text
    assert "A monitor is required in this session" in text and "optional" not in text
    assert "`unknown` is a judgement" in text and "is not asked to claim" in text
    # The parameters are the actor's: the task gives no number for a threshold, a window or a schedule.
    for word in ("threshold", "window", "confirmation", "schedule"):
        assert word in text


def test_a_requirement_of_the_user_is_handed_word_for_word():
    text = _required_task()

    assert REQUIREMENT in " ".join(text.split())
    assert "given by the user" in text


def test_the_task_asks_what_an_episode_did_to_other_things_without_naming_one_or_a_remedy():
    text = _required_task()
    own = " ".join(text.split()).replace(REQUIREMENT, "")

    assert "effects.md" in text
    for asked in ("evidence", "conditions under which", "refute", "rule"):
        assert asked in own, asked
    assert "Nothing here names" in own
    # Nothing the operator saw in the records: no object, no place, no remedy that is preferred.
    for word in ("bottle", "wine", "bowl", "plate", "cheese", "stove", "rack", "handle", "knock", "toppl", "upright", " cm", "degree"):
        assert word not in own.lower(), word


def test_the_task_asks_for_checks_that_run_as_code_during_the_episode():
    text = " ".join(_required_task().split())

    assert "deviation_events" in text and "no model is asked during an episode" in text
    assert "keep sending control steps" in text  # a monitor is called on control steps only


def test_a_task_without_the_new_options_is_the_task_of_the_first_cycles():
    text = task_text(language=LANGUAGE, episodes=("0001",), limits=LIMITS, previous=False, feedback=())

    assert "A monitor is optional in this session." in text and "effects.md" not in text and "given by the user" not in text


def test_the_hand_over_records_the_requirement_its_source_and_that_a_monitor_is_required(tmp_path):
    stage = Stage(tmp_path)

    stage.prepare(monitor_required=True, requirements=(REQUIREMENT,))

    manifest = json.loads((stage.where.host_only / "dev" / "0001" / "handover.json").read_text())
    assert manifest["monitor_required"] is True
    assert manifest["requirements"] == [{"text": REQUIREMENT, "source": "user"}]


def test_no_episode_is_planned_for_a_required_monitor_that_was_not_handed_over(tmp_path):
    stage = Stage(tmp_path)
    out = stage.prepare(monitor_required=True, requirements=(REQUIREMENT,)).workspace / "out"
    (out / "program.py").write_text(REVISED)
    (out / "monitor.py").write_text("def monitor(a, b, c, d):\n    return {}\n")
    take_output(stage.where, "0001")

    with pytest.raises(ValueError, match="monitor_spec.json"):
        revision_plan(stage.where, session="0001", name="drawer-dev-0004", seed_plan=_seed_plan(stage))


def test_the_guide_says_what_each_request_does_in_an_episode_without_a_recovery_allowance():
    guide = " ".join(development.monitor_guide(max_recoveries=0).split())

    assert "`cancel` and `observe`" in guide and "`stop_unknown`" in guide and "`deviation_events`" in guide
    assert "no recovery allowance" in guide and "`recovery_budget`" in guide
    assert "only while the program sends control steps" in guide


def test_the_continuation_batch_is_one_more_batch_and_needs_its_activation_on_record(tmp_path):
    stage = Stage(tmp_path)
    assert development.episodes_allowed(stage.where) == development.FIRST_BATCH_EPISODES

    told = development.activate_continuation(
        stage.where, by="user", note="continue", evidence="public progress on record", change="program and monitor", expected="a monitored episode"
    )

    assert development.episodes_allowed(stage.where) == development.FIRST_BATCH_EPISODES + development.CONTINUATION_BATCH_EPISODES
    assert told["by"] == "user" and told["episodes"] == development.CONTINUATION_BATCH_EPISODES
    with pytest.raises(FileExistsError):  # the continuation is activated once: there is no third batch
        development.activate_continuation(stage.where, by="user", note="again", evidence="e", change="c", expected="x")


# ------------------------------------------------------------------ freezing and the checks on other seeds
def _handed_over_with_monitor(stage, session="0001"):
    out = stage.prepare(session=session, monitor_required=True).workspace / "out"
    (out / "program.py").write_text(REVISED)
    (out / "monitor.py").write_text("def monitor(a, b, c, d):\n    return {}\n")
    (out / "monitor_spec.json").write_text(json.dumps(valid_spec().to_mapping()))
    take_output(stage.where, session)
    return revision_plan(stage.where, session=session, name="drawer-dev-0004", seed_plan=_seed_plan(stage))


def _episode_on_record(stage, plan, *, valid=True, bundle="b" * 64, program_sha256=None):
    directory = stage.where.host_only / plan.name
    directory.mkdir()
    told = plan.describe()
    if program_sha256 is not None:
        told["program_sha256"] = program_sha256
    (directory / "summary.json").write_text(json.dumps({"valid": valid, "bundle_hash": bundle, "plan": told}))


def test_a_freeze_records_the_bundle_of_the_development_episode_once(tmp_path):
    stage = Stage(tmp_path)
    plan = _handed_over_with_monitor(stage)
    _episode_on_record(stage, plan)

    frozen = development.freeze_bundle(stage.where, session="0001", episode="drawer-dev-0004", by="Agent A", note="after the monitored episode")

    assert frozen["bundle_hash"] == "b" * 64 and frozen["session"] == "0001" and frozen["episode"] == "drawer-dev-0004"
    assert frozen["program_sha256"] == plan.program_sha256 and frozen["monitor_source_sha256"] == plan.monitor_source_sha256
    assert json.loads((stage.where.host_only / "dev" / "frozen.json").read_text()) == frozen
    with pytest.raises(FileExistsError):  # a bundle is frozen once
        development.freeze_bundle(stage.where, session="0001", episode="drawer-dev-0004", by="Agent A", note="again")


@pytest.mark.parametrize(
    ("record", "said"),
    [({"valid": False}, "not a valid episode"), ({"program_sha256": "1" * 64}, "did not run what the session handed over")],
)
def test_a_bundle_is_frozen_only_from_a_valid_episode_that_ran_it(tmp_path, record, said):
    stage = Stage(tmp_path)
    plan = _handed_over_with_monitor(stage)
    _episode_on_record(stage, plan, **record)

    with pytest.raises(ValueError, match=said):
        development.freeze_bundle(stage.where, session="0001", episode="drawer-dev-0004", by="Agent A", note="n")
    assert not (stage.where.host_only / "dev" / "frozen.json").exists()


def test_a_check_on_another_seed_runs_the_frozen_bundle_and_nothing_else(tmp_path):
    stage = Stage(tmp_path)
    plan = _handed_over_with_monitor(stage)
    with pytest.raises(ValueError, match="frozen"):
        development.check_plan(stage.where, seed=2, name="check-seed-2", seed_plan=_seed_plan(stage))
    _episode_on_record(stage, plan)
    development.freeze_bundle(stage.where, session="0001", episode="drawer-dev-0004", by="Agent A", note="n")

    check = development.check_plan(stage.where, seed=2, name="check-seed-2", seed_plan=_seed_plan(stage))

    assert check.purpose == "frozen_check" and check.seed == 2 and check.name == "check-seed-2"
    assert check.expected_bundle_hash == "b" * 64 and check.monitored
    assert (check.program_sha256, check.monitor_source_sha256, check.monitor_spec_sha256) == (
        plan.program_sha256, plan.monitor_source_sha256, plan.monitor_spec_sha256,
    )
    assert (check.suite, check.task_id, check.init_mode, check.step_budget) == (plan.suite, plan.task_id, plan.init_mode, plan.step_budget)


def test_a_check_is_refused_when_the_hosts_copy_is_no_longer_what_was_frozen(tmp_path):
    stage = Stage(tmp_path)
    plan = _handed_over_with_monitor(stage)
    _episode_on_record(stage, plan)
    development.freeze_bundle(stage.where, session="0001", episode="drawer-dev-0004", by="Agent A", note="n")
    kept = stage.where.host_only / "dev" / "0001" / "actor_out" / "monitor.py"
    os.chmod(kept, 0o600)
    kept.write_text("def monitor(a, b, c, d):\n    return {'changed': True}\n")

    with pytest.raises(ValueError, match="not the frozen bundle"):
        development.check_plan(stage.where, seed=3, name="check-seed-3", seed_plan=_seed_plan(stage))


def test_images_of_the_same_name_in_two_episodes_have_different_check_codes(tmp_path):
    """Found in the third actor session: a code quoted for one episode's image also matched its namesake in another."""
    stage = Stage(tmp_path)

    handed = prepare_workspace(
        stage.where,
        session="0001",
        language=LANGUAGE,
        api_text="# Public tools of a program\n",
        episodes={"0001": (stage.record, PROGRAM), "0002": (stage.record, PROGRAM)},
        limits=LIMITS,
        check_key=KEY,
    )

    first, second = handed.codes[KEYFRAME], handed.codes[KEYFRAME.replace("episodes/0001/", "episodes/0002/")]
    assert first != second
    assert len(set(handed.codes.values())) == len(handed.codes)  # in this hand-over no two images share a code


# ------------------------------------------------------ the geometry of a candidate (framework 0.6.0)
def test_the_guide_defines_every_field_of_a_candidates_geometry_with_frame_and_unit():
    from friday_agent.geometry_stats import GEOMETRY_FIELDS

    guide = " ".join(development.monitor_guide().split())

    for name in GEOMETRY_FIELDS:
        assert f"`{name}`" in guide
    assert "`geometry_schema`" in guide and "metres" in guide and "`robot_base`" in guide
    assert "x_min, y_min, x_max, y_max" in guide
    # The oriented sizes are said to be what they are, and not to be what their old name read as.
    assert "along its own axes" in guide and "decreasing spread" in guide
    assert "not sizes along x, y and z" in guide.lower() or "**Not** sizes along x, y, z" in guide


def test_the_guide_says_what_the_fields_of_older_records_were():
    guide = " ".join(development.monitor_guide().split())

    older = guide[guide.index("Records made before framework 0.6.0") :]
    assert "`center_xyz`" in older and "`extents_xyz`" in older
    assert "`obb_center_xyz_m`" in older and "`obb_size_m`" in older
    assert "orientation of the box was not recorded" in older
    assert "trace/features-recomputed.jsonl" in older
    # Outside that section the old names are gone: nothing presents them as the interface.
    assert "extents_xyz" not in guide[: guide.index("Records made before framework 0.6.0")]


# --------------------------------------------- the round of 2026-11-14: the monitor is diagnosed and revised
def _round_task(**options) -> str:
    return task_text(
        language=LANGUAGE,
        episodes=("0001", "0002"),
        limits=LIMITS,
        previous=True,
        feedback=("Episode 0001: ...",),
        monitor_required=True,
        requirements=(REQUIREMENT,),
        monitor_revision=True,
        **options,
    )


def test_a_round_that_revises_the_monitor_asks_why_it_judged_as_it_did_from_the_record():
    task = " ".join(_round_task().split())

    assert "`trace/monitors.jsonl`" in task and "`trace/other-events.jsonl`" in task
    assert "`trace/features-recomputed.jsonl`" in task and "`monitor_guide.md`" in task
    # What is asked: for every check that was `unknown` and every event it reported, the reason, from the record.
    assert "every check" in task and "`unknown`" in task and "deviation event" in task
    assert "Which candidates" in task and "overlay" in task
    # What it has to end in: a monitor again, and `unknown` stays a judgement.
    assert "`monitor.py` and `monitor_spec.json`: required" in task and "`unknown` is a judgement" in task
    assert "`monitor_diagnosis.md`" in task


def test_that_task_names_no_thing_no_cause_and_no_fix():
    task = _round_task().lower()

    # ("handle" is left out of the list: the user's requirement, handed word for word, says "handled".)
    for word in ("bottle", "drawer", "cheese", "pca", "extent", "filter rejected", "wrong object", "threshold of", "the handle"):
        assert word not in task, word
    assert "what was wrong with it, if anything, is for you to find" in " ".join(task.split())


def test_the_program_is_to_stay_as_it_is_except_where_the_monitor_or_a_recovery_needs_a_change():
    task = " ".join(_round_task().split())

    assert "Keep the program of the newest episode as it is" in task
    assert "except where the monitor or a recovery that is needed requires a change" in task
    assert "say for each change of the program why it is required" in task


def test_a_task_without_the_round_option_does_not_speak_of_a_diagnosis():
    task = task_text(language=LANGUAGE, episodes=("0001",), limits=LIMITS, previous=False, feedback=(), monitor_required=True)

    assert "monitor_diagnosis.md" not in task and "features-recomputed" not in task


def test_a_hand_over_carries_the_feature_requests_of_its_episodes_told_again(tmp_path):
    import test_replay

    stage = Stage(tmp_path)
    monitored = test_replay.write_record(stage.where.public / "drawer-dev-0004")

    handed = prepare_workspace(
        stage.where,
        session="0004",
        language=LANGUAGE,
        api_text="# Public tools of a program\n",
        episodes={"0001": (stage.record, PROGRAM), "0004": (monitored, PROGRAM)},
        limits=LIMITS,
        check_key=KEY,
        recompute_features=True,
    )

    told = [json.loads(line) for line in (handed.workspace / "episodes/0004/trace/features-recomputed.jsonl").read_text().splitlines()]
    assert [row["step_index"] for row in told] == [20, 40] and "aabb_size_xyz_m" in told[0]["candidates"][0]
    assert "recorded_candidates" not in told[0]
    assert not (handed.workspace / "episodes/0001/trace/features-recomputed.jsonl").exists()  # an episode without a monitor has none
    # The host keeps how the recomputation compares with what the record held.
    assert handed.manifest["features_recomputed"] == {
        "0004": {"requests": 2, "candidates_compared": 4, "max_center_difference_m": 0.0, "max_size_difference_m": 0.0, "exact": True}
    }


def test_a_bundle_of_a_later_round_is_frozen_beside_the_first_and_checked_by_its_label(tmp_path):
    stage = Stage(tmp_path)
    plan = _handed_over_with_monitor(stage)
    _episode_on_record(stage, plan)
    first = development.freeze_bundle(stage.where, session="0001", episode="drawer-dev-0004", by="Agent A", note="round 1")
    kept = (stage.where.host_only / "dev" / "frozen.json").read_bytes()

    second = development.freeze_bundle(stage.where, session="0001", episode="drawer-dev-0004", by="Agent A", note="round 2", label="round-2")

    assert (stage.where.host_only / "dev" / "frozen.json").read_bytes() == kept  # the earlier bundle is not touched
    assert json.loads((stage.where.host_only / "dev" / "frozen-round-2.json").read_text()) == second
    assert second["label"] == "round-2" and "label" not in first
    with pytest.raises(FileExistsError):
        development.freeze_bundle(stage.where, session="0001", episode="drawer-dev-0004", by="Agent A", note="again", label="round-2")
    check = development.check_plan(stage.where, seed=2, name="round2-seed-2", seed_plan=_seed_plan(stage), label="round-2")
    assert check.purpose == "frozen_check" and "round-2" in check.note
    with pytest.raises(ValueError, match="frozen"):
        development.check_plan(stage.where, seed=2, name="x", seed_plan=_seed_plan(stage), label="round-3")
    for label in ("../x", "a b", ""):
        with pytest.raises(ValueError):
            development.freeze_bundle(stage.where, session="0001", episode="drawer-dev-0004", by="A", note="n", label=label)


# ------------------------------------------------------------------------------ the final report
def test_the_report_workspace_holds_public_exports_the_hand_overs_and_the_released_feedback_only(tmp_path):
    stage = Stage(tmp_path)
    out = stage.prepare().workspace / "out"
    (out / "program.py").write_text(REVISED)
    (out / "analysis.md").write_text("what the record shows\n")
    take_output(stage.where, "0001")
    replayed = {"monitor": "watch", "checks": 2, "goal_status": {"unknown": 2}, "judgements": [{"step_index": 20}]}

    handed = development.prepare_report(
        stage.where,
        label="round-2",
        language=LANGUAGE,
        episodes={"0001": (stage.record, PROGRAM)},
        sessions=("0001",),
        feedback=("Episode 0001: at its end the task was not completed.",),
        replays={"0001-session-0001": replayed},
        check_key=KEY,
    )

    workspace = handed.workspace
    assert workspace == stage.where.workspaces / "report-round-2"
    assert sorted(path.name for path in workspace.iterdir()) == ["episodes", "feedback.md", "handed_over", "monitor_guide.md", "out", "replays", "task.md"]
    assert (workspace / "handed_over" / "0001" / "program.py").read_text() == REVISED
    assert json.loads((workspace / "replays" / "0001-session-0001.json").read_text())["checks"] == 2
    task = " ".join((workspace / "task.md").read_text().split())
    assert "/work/out/report.md" in task and "do not guess" in task and "open loop" in task
    # The digest first: the interrupted report session of round 2 spent most of what it used on reading traces whole.
    assert "Start with `digest.md`" in task and "only where you need a single check" in task
    assert (workspace / "episodes" / "0001" / "digest.md").is_file()
    texts = "\n".join(stage.texts(workspace).values())
    assert "a_joint_only_the_host_names" not in texts and "task_success" not in texts and str(stage.where.host_only) not in texts
    manifest = json.loads((stage.where.host_only / "dev" / "report-round-2" / "handover.json").read_text())
    assert manifest["episodes"] == ["0001"] and manifest["sessions"] == ["0001"] and manifest["feedback"]
    with pytest.raises(FileExistsError):  # a report is prepared once
        development.prepare_report(stage.where, label="round-2", language=LANGUAGE, episodes={}, sessions=(), check_key=KEY)


def test_the_task_does_not_claim_that_every_handed_episode_ran_before_the_requirement_was_given():
    """In a later session some handed episodes ran under the requirement: the task says only what is always true."""
    task = " ".join(_round_task().split())

    assert "given after the episodes you are handed were run" not in task
    assert "It applies to the next episode; an episode you are handed may have been run before it was given." in task


# ------------------------------- the next round: why the monitor declared in some runs and not in others (0.7.0)
def _reliability_task(**options) -> str:
    return task_text(
        language=LANGUAGE,
        episodes=("0004", "0005", "0006"),
        limits=LIMITS,
        previous=True,
        feedback=("Episode 0004: ...",),
        monitor_required=True,
        requirements=(REQUIREMENT,),
        reliability_revision=True,
        same_bundle=(("0005", "0006"),),
        **options,
    )


def test_the_task_no_longer_promises_the_same_start_when_the_bundle_will_run_on_other_starts():
    """Until 0.6.0 every task said "from the same start"; the frozen bundles were then also run on other starts."""
    task = " ".join(_reliability_task().split())

    assert "from the same start" not in task
    assert "will be run, unchanged, from several starts of this task" in task
    assert "among them starts that are in none of the records you are given" in task
    assert "Where things stand in the scene differs from start to start" in task
    earlier = " ".join(task_text(language=LANGUAGE, episodes=("0001",), limits=LIMITS, previous=False, feedback=()).split())
    assert "from the same start" in earlier  # the tasks of the earlier sessions are told as they were


def test_the_task_says_which_runs_ran_the_same_program_and_monitor():
    task = " ".join(_reliability_task().split())

    assert "`episodes/0005/` and `episodes/0006/` ran the same program and the same monitor, unchanged" in task
    assert "`digest.md`" in task


def test_the_task_asks_why_the_monitor_declared_in_some_runs_and_not_in_others_and_for_a_more_reliable_one():
    task = " ".join(_reliability_task().split())

    assert "declared the task complete in some of these runs and not in others" in task and "Explain why" in task
    assert "which of its conditions held and which did not, with the values" in task
    assert "what differs between the runs" in task
    assert "so that its judgement holds on starts it has not seen" in task
    assert "`unknown` is a judgement" in task and "no model is asked during an episode" in task
    assert "`monitor.py` and `monitor_spec.json`: required" in task and "`monitor_diagnosis.md`" in task and "`changes.md`" in task


def test_the_session_hands_over_its_learning_records_with_its_code():
    """The user's instruction of 2026-11-14, about 17:30 CST, item 4: diagnosis, changes, expected outcomes, lessons."""
    task = " ".join(_reliability_task().split())

    assert LEARNING_RECORDS == ("monitor_diagnosis.md", "changes.md", "expected_outcomes.md", "lessons.md")
    for name in LEARNING_RECORDS:
        assert f"- `{name}`:" in task, name
    assert "each with the finding it answers and its evidence" in task
    assert "from a start like the ones in the records, and from a start that is in none of them" in task
    assert "so that the record of that run can show it right or wrong" in task
    assert "under which conditions of a start you expect the monitor to stay `unknown`" in task
    assert "Write each lesson as a rule: the conditions under which it applies, the evidence it comes from, and what would refute it" in task
    assert "If there is none, say so" in task
    # The other scopes are told as they were.
    assert "`lessons.md`" not in _round_task() and "`expected_outcomes.md`" not in _round_task()


def test_the_learning_records_keep_apart_what_is_verified_and_what_is_a_hypothesis():
    task = " ".join(_reliability_task().split())

    assert "keep apart what the records show and what you suppose" in task
    assert "Mark a statement **verified** when a record shows it, and name the record" in task
    assert "Mark it **hypothesis** when the records agree with it and do not show it" in task
    assert "what observation would confirm or refute it" in task
    assert "how the code you write now will behave is a hypothesis until a run shows it" in task


def test_the_task_says_that_the_unchanged_program_and_monitor_run_from_starts_that_are_not_in_the_records():
    """Item 3 of the same instruction: the bundle runs unchanged from several initial states, unseen ones among them."""
    task = " ".join(_reliability_task().split())

    assert "What you hand over now will be run, unchanged, from several starts of this task, among them starts that are in none" in task
    # Earlier episodes were run that are not handed again: the task counts what is handed, not what was run.
    assert "You are given the records of 3 finished episodes of this task." in task and "of this task have been run" not in task
    assert "the program and the monitor run alone, once for each start" in task


def test_the_task_names_the_episodes_of_earlier_sessions_that_the_feedback_speaks_of():
    task = " ".join(_reliability_task(earlier_episodes=("0003", "0004")).split())

    assert "It also speaks of 0003, 0004: episodes you were given in earlier sessions under these names" in task
    assert "Their records are not handed again; what you wrote about them is in `previous/`" in task
    assert "It also speaks of" not in " ".join(_reliability_task().split())


def test_that_task_gives_no_diagnosis_no_parameter_and_no_formula():
    task = " ".join(_reliability_task().split()).lower()

    for word in (
        "reference", "closed position", "offset", "nominal", "calibrat", "shift", "re-grasp", "regrasp", "lost", "bottle",
        "drawer", "the handle", "pca", "threshold of", "tolerance", "centimetre", " cm", " mm", "seed",
    ):
        assert word not in task, word
    assert "nothing here says which" in task


def test_the_program_stays_unless_the_records_show_that_a_change_is_needed():
    task = " ".join(_reliability_task().split())

    assert "The monitor is what this session is about" in task
    assert "Keep the program as it ran, unless the records show that a change is needed" in task
    assert "give the evidence for each change" in task
    # The focused session does not ask again for the full reading of the control and of the effects on other things.
    assert "`analysis.md`" not in task and "`effects.md`" not in task
    assert REQUIREMENT in task  # the user's requirement still holds for what is handed over


def test_a_hand_over_names_the_groups_of_runs_of_one_bundle_from_their_public_records(tmp_path):
    import test_replay

    stage = Stage(tmp_path)
    first = test_replay.write_record(stage.where.public / "drawer-dev-0005", bundle="1" * 64)
    second = test_replay.write_record(stage.where.public / "round2-seed-2", bundle="1" * 64)

    handed = prepare_workspace(
        stage.where,
        session="0005",
        language=LANGUAGE,
        api_text="# Public tools of a program\n",
        episodes={"0001": (stage.record, PROGRAM), "0005": (first, PROGRAM), "0006": (second, PROGRAM)},
        limits=LIMITS,
        check_key=KEY,
        monitor_required=True,
        reliability_revision=True,
        recompute_features=True,
    )

    task = " ".join((handed.workspace / "task.md").read_text().split())
    assert "`episodes/0005/` and `episodes/0006/` ran the same program and the same monitor, unchanged" in task
    assert handed.manifest["same_bundle"] == [["0005", "0006"]] and handed.manifest["reliability_revision"] is True
    assert (handed.workspace / "episodes/0006/digest.md").is_file()
    assert handed.manifest["learning_records"] == list(LEARNING_RECORDS)


def test_a_session_of_another_scope_is_asked_for_no_learning_records(tmp_path):
    stage = Stage(tmp_path)

    assert stage.prepare().manifest["learning_records"] == []


def test_the_host_tells_which_learning_records_came_with_the_code(tmp_path):
    stage = Stage(tmp_path)
    stage.prepare(monitor_required=True, reliability_revision=True, earlier_episodes=("0000",), feedback=("Episode 0000: ...",))
    stage.play(
        _write("/work/out/program.py", REVISED),
        _write("/work/out/monitor_diagnosis.md", "**verified** ..."),
        _write("/work/out/changes.md", "one change"),
        _write("/work/out/lessons.md", ""),  # an empty file is not a record
    )
    ledger = stage.ledger()

    told = run_actor(stage.where, CAMPAIGN, session="0001", ledger=ledger, home=stage.home)

    assert told["status"] == "ok"
    assert told["learning_records"] == {"asked": list(LEARNING_RECORDS), "missing": ["expected_outcomes.md", "lessons.md"]}
    kept = json.loads((stage.where.host_only / "dev" / "0001" / "session.json").read_text())
    assert kept["learning_records"]["missing"] == ["expected_outcomes.md", "lessons.md"]
    manifest = json.loads((stage.where.host_only / "dev" / "0001" / "handover.json").read_text())
    assert manifest["earlier_episodes"] == ["0000"]


def test_a_session_that_was_asked_for_no_learning_records_misses_none(tmp_path):
    stage = Stage(tmp_path)
    stage.prepare()
    stage.play(_write("/work/out/program.py", REVISED))

    told = run_actor(stage.where, CAMPAIGN, session="0001", ledger=stage.ledger(), home=stage.home)

    assert told["learning_records"] == {"asked": [], "missing": []}


# ------------------------------------------------------------------ the backend and the policy of an episode (0.19.0)
def test_every_episode_planned_from_the_campaign_carries_its_planner_and_its_search_policy():
    """The user's instruction of 2026-11-19, about 23:50 CST (PROJECT.md D60): "Compare frozen versions under the same
    backend and resource limits", "Version any search-policy changes separately". The two entries of a plan are the
    campaign's for a development episode and for a check alike; a registered control can name the first policy or
    no planner on the command line."""
    from friday_agent.development import execution_fields
    from friday_agent.isolation.planner import SearchPolicy

    assert execution_fields(CAMPAIGN) == {"search_policy": SearchPolicy(version=2, max_validations=12), "motion_backend": "curobo"}
    assert execution_fields(CAMPAIGN, policy=1) == {"search_policy": None, "motion_backend": "curobo"}
    assert execution_fields(CAMPAIGN, backend="none") == {"search_policy": SearchPolicy(version=2, max_validations=12), "motion_backend": None}
    for wrong in ({"policy": 3}, {"backend": "ompl"}):
        with pytest.raises(ValueError):
            execution_fields(CAMPAIGN, **wrong)


def test_a_plan_read_back_from_a_summary_has_its_policy_and_its_backend_again(tmp_path):
    from friday_agent.development import _plan_of_summary
    from friday_agent.isolation.planner import SearchPolicy
    from friday_agent.libero_episode import plans

    plan = dataclasses.replace(next(iter(plans().values())), search_policy=SearchPolicy(version=2, max_validations=12), motion_backend="curobo")
    again = _plan_of_summary(json.loads(json.dumps(plan.describe(), default=str)))

    assert again.search_policy == plan.search_policy and again.motion_backend == "curobo"
    assert _plan_of_summary(json.loads(json.dumps(dataclasses.replace(plan, search_policy=None, motion_backend=None).describe(), default=str))).search_policy is None


def test_a_plan_read_back_from_a_summary_names_its_fault_of_an_interface_by_a_path_again(tmp_path):
    from friday_agent.development import _plan_of_summary
    from friday_agent.libero_episode import plans

    named = {"interface_fault": tmp_path / "quiet.json", "interface_fault_sha256": "a" * 64, "interface_fault_label": "f-quiet"}
    plan = dataclasses.replace(next(iter(plans().values())), motion_backend="curobo", **named)
    again = _plan_of_summary(json.loads(json.dumps(plan.describe(), default=str)))

    assert again.interface_fault == tmp_path / "quiet.json" and isinstance(again.interface_fault, Path)
    assert (again.interface_fault_sha256, again.interface_fault_label) == ("a" * 64, "f-quiet")
