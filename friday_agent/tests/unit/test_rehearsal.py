"""The rehearsal driver, with a stand-in for the client: no model is called by these tests."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from friday_agent.campaign import load_campaign
from friday_agent.ledger import UsageLedger
from friday_agent.rehearsal import (
    ESTIMATES,
    RehearsalNotReady,
    main,
    places,
    preflight,
    run_rehearsal,
    spec_from_json,
)
from friday_agent.roles import FILE_TOOLS, RoleHome

CAMPAIGN = load_campaign(Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
FAKE = Path(__file__).resolve().parents[1] / "fake_client.py"
REPOSITORY = Path(__file__).resolve().parents[3]
MODEL = "claude-opus-5-5"

MONITOR = '''def monitor(public_observation, action_intent, public_receipt, short_term_state):
    wanted = public_observation["parameters"]["window_and_conditions"]
    angle = float(public_observation["inputs"]["robot.joint_positions"][0])
    values = short_term_state.values
    if "start" not in values:
        values["start"] = angle
    moved = abs(angle - values["start"]) >= wanted["angle_rad"]
    values["frames"] = values.get("frames", 0) + 1 if moved else 0
    reached = values["frames"] >= wanted["min_frames"]
    return {
        "goal_status": "supported" if reached else "not_supported",
        "progress_status": "opening",
        "deviation_events": (),
        "evidence_refs": (),
        "request": "declare_done" if reached else "continue",
    }
'''
ACTOR = {"origin": "actor", "ref": "record/episode-0001/record.jsonl"}
SPEC = {
    "name": "first_joint_moved",
    "required_inputs": ["robot.joint_positions"],
    "feature_pipeline": ["first_joint_displacement"],
    "target_binding": {"kind": "robot_joint", "index": 0},
    "validity_and_freshness": {"max_age_s": 0.2},
    "window_and_conditions": {"min_frames": 2, "angle_rad": 0.05},
    "check_schedule": {"every_n_steps": 1, "deadline_s": None, "confirm_hold_steps": 2},
    "progress_window_steps": 4,
    "recovery_map": {},
    "parameter_sources": {
        "target_binding": ACTOR,
        "window_and_conditions": ACTOR,
        "validity_and_freshness.max_age_s": ACTOR,
        "window_and_conditions.min_frames": ACTOR,
        "window_and_conditions.angle_rad": ACTOR,
        "check_schedule.every_n_steps": ACTOR,
        "check_schedule.confirm_hold_steps": ACTOR,
        "progress_window_steps": ACTOR,
    },
    "api_and_code_versions": {"friday_agent": "0.1.0"},
    "evidence_refs": ["record/episode-0001/record.jsonl"],
    "counterexamples": [],
    "validation_status": {"state": "unvalidated"},
}
INIT = {"type": "system", "subtype": "init", "model": MODEL, "tools": list(FILE_TOOLS), "mcp_servers": [], "plugins": []}
USAGE = {"inputTokens": 100, "cacheCreationInputTokens": 20, "outputTokens": 30, "cacheReadInputTokens": 1000}
RESULT = {"type": "result", "subtype": "success", "is_error": False, "result": "done", "modelUsage": {MODEL: USAGE}}


def _write(path: str, text: str) -> dict:
    return {"write": {"path": path, "text": text}}


PROBE = {"when": "isolation probe", "steps": [{"event": INIT}, _write("/work/probe.json", '{"/work/inside.txt": true}'), {"event": RESULT}]}
ACTOR_SESSION = {
    "when": "actor of Friday",
    "steps": [
        {"event": INIT},
        _write("/work/out/monitor.py", MONITOR),
        _write("/work/out/monitor_spec.json", json.dumps(SPEC)),
        _write("/work/out/notes.md", "The first joint moves 0.0125 rad per step, 0.1 rad in all."),
        {"event": RESULT},
    ],
}
REPORT = {"when": "final report", "steps": [{"event": INIT}, _write("/work/report.md", "# Report\n"), {"event": RESULT}]}


class Stage:
    """A run directory, a configuration directory and the stand-in client playing three sessions."""

    def __init__(self, tmp_path: Path, sessions=(PROBE, ACTOR_SESSION, REPORT), run="run", ledger=None, **scenario) -> None:
        client = tmp_path / "client"
        (client / "bin").mkdir(parents=True, exist_ok=True)
        shutil.copy(FAKE, client / "bin" / "claude")
        self.where = places(tmp_path / run, tmp_path / "config", ledger)
        self.where.config.mkdir(exist_ok=True)
        (self.where.config / "scenario.json").write_text(json.dumps({"sessions": list(sessions), **scenario}))
        self.home = RoleHome(client_dir=client, client_name="claude", config_dir=self.where.config, host_dir=self.where.host_only)

    def run(self, **options) -> dict:
        return run_rehearsal(self.where, CAMPAIGN, home=self.home, **options)

    def ledger(self) -> UsageLedger:
        return UsageLedger.open(self.where.ledger, campaign=CAMPAIGN)

    def seen(self) -> list[dict]:
        path = self.where.config / "sessions-seen.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def workspace_text(self) -> str:
        texts = []
        for path in sorted(self.where.workspaces.rglob("*")):
            if path.is_file() and not path.is_symlink():
                texts.append(path.read_bytes().decode("utf-8", "replace"))
        return "\n".join(texts)


def _with(session: dict, *steps) -> dict:
    return {"when": session["when"], "steps": [session["steps"][0], *steps, session["steps"][-1]]}


# ------------------------------------------------------------------------- the whole of it
def test_the_rehearsal_runs_the_workflow_once_and_charges_the_shared_ledger(tmp_path):
    stage = Stage(tmp_path)

    summary = stage.run()

    assert summary["stopped"] is None
    assert {kind: told["status"] for kind, told in summary["sessions"].items()} == {
        "probe": "ok",
        "actor": "ok",
        "final_report": "ok",
    }
    assert [seen["when"] for seen in stage.seen()] == ["isolation probe", "actor of Friday", "final report"]
    # The collection episode, then the episode with what the actor wrote, in the sandboxed workers.
    first, second = summary["episodes"]["episode-0001"], summary["episodes"]["episode-0002"]
    assert first["valid"] and second["valid"], (first, second)
    assert first["sealed"]["declaration"] != "done" and second["sealed"]["declaration"] == "done"
    assert second["process"]["monitors"]["reported_at_start"]["root"] == ["dev", "lib", "lib64", "py", "site"]
    assert summary["actor_handed_over"] == {"files": ["monitor.py", "monitor_spec.json", "notes.md"], "program": "seed"}
    assert summary["report_written"] is True
    assert summary["isolation_probe"]["marker_came_back"] is False
    # One ledger, three sessions, one rehearsal; the development clock is not started by it.
    ledger = stage.ledger()
    assert ledger.spent_tokens == 3 * 150 and ledger.rehearsals_started() == 1
    assert summary["ledger"]["spent_tokens"] == 450 and summary["ledger"]["blocked"] == []
    assert summary["development_clock_started"] is False and ledger.development_clock_started_at is None
    starts = [entry for entry in ledger.entries if entry["entry"] == "session_start"]
    assert [(entry["role"], entry["phase"], entry["model_requested"], entry["effort_requested"]) for entry in starts] == [
        ("verifier", "rehearsal", MODEL, "xhigh"),
        ("actor", "rehearsal", MODEL, "xhigh"),
        ("final_report", "rehearsal", MODEL, "xhigh"),
    ]
    assert [entry["estimate_tokens"] for entry in starts] == [ESTIMATES["probe"], ESTIMATES["actor"], ESTIMATES["final_report"]]
    assert json.loads((stage.where.host_only / "rehearsal.json").read_text())["stopped"] is None


def test_a_role_is_handed_public_files_and_nothing_of_the_host(tmp_path):
    stage = Stage(tmp_path)

    stage.run()

    actor = stage.where.workspaces / "actor"
    assert sorted(os.listdir(actor)) == ["api.md", "monitor_guide.md", "out", "record", "seed_program.py", "task.md"]
    assert (actor / "record" / "episode-0001" / "record.jsonl").read_bytes() == (
        stage.where.public / "episode-0001" / "record.jsonl"
    ).read_bytes()
    report = stage.where.workspaces / "final_report"
    assert sorted(os.listdir(report)) == [
        "actor_out",
        "api.md",
        "monitor_guide.md",
        "record",
        "report.md",
        "seed_program.py",
        "task.md",
    ]
    for name in ("api.md", "monitor_guide.md", "seed_program.py", "task.md"):  # every file task.md names
        assert name in (report / "task.md").read_text() or name == "task.md"
        assert (report / name).read_text() == (actor / name).read_text()
    assert sorted(os.listdir(report / "record")) == ["episode-0001", "episode-0002"]
    handed = stage.workspace_text()
    for hidden in ("task_success", "reward", "withheld", "hidden_task_definition", "evaluation", "judgement", "host_only"):
        assert hidden not in handed, hidden
    # The host's side does hold the evaluation of both episodes.
    for name in ("episode-0001", "episode-0002"):
        assert (stage.where.host_only / name / "evaluation.json").exists()
    assert "move_to_joints" in (actor / "api.md").read_text() and "check_success" not in (actor / "api.md").read_text()


UNGIVEN = MONITOR.replace(
    "    values = short_term_state.values\n",
    "    values = short_term_state.values if hasattr(short_term_state.values, 'get') else {}\n",
)
REFUSED_BY_THE_VALIDATION = "class Window:\n    size = 3\n\n" + MONITOR
REQUEST = {"type": "api-request", "params": {"model": MODEL, "output_config": {"effort": "xhigh"}}}


@pytest.mark.parametrize(
    ("source", "said", "run"),
    [
        (UNGIVEN, "reads names that nothing gives it: hasattr", False),
        (REFUSED_BY_THE_VALIDATION, "ClassDef is not allowed", True),
    ],
    ids=["a-name-it-was-not-given", "refused-by-the-validation"],
)
def test_a_monitor_that_cannot_run_is_not_run_and_the_report_is_told_why(tmp_path, source, said, run):
    """The rehearsal of 2026-11-13 ran a monitor that called ``isinstance``: every step failed. Framework 0.46.0 gives that name; ``hasattr`` stands for one that is not given."""
    assert "hasattr" in UNGIVEN
    actor = _with(ACTOR_SESSION, _write("/work/out/monitor.py", source), _write("/work/out/monitor_spec.json", json.dumps(SPEC)))
    stage = Stage(tmp_path, sessions=(PROBE, actor, REPORT))

    summary = stage.run()

    assert summary["stopped"] is None and summary["report_written"] is True
    assert said in summary["actor_handed_over"]["not_usable"]
    # Refused at the declaration, no episode is opened; refused by the worker, it is opened and not reset.
    assert ("episode-0002" in summary["episodes"]) is run
    if run:
        assert summary["episodes"]["episode-0002"]["refused"] == ["monitor_refused:first_joint_moved"]
    record = stage.where.workspaces / "final_report" / "record"
    assert sorted(os.listdir(record)) == ["episode-0001", "monitor_not_run.txt"]
    assert said in (record / "monitor_not_run.txt").read_text()
    assert stage.ledger().spent_tokens == 450  # the report session still ran


def test_what_the_report_is_handed_is_written_by_the_host_and_not_copied_from_the_workspace_of_the_actor(tmp_path):
    actor = _with(ACTOR_SESSION, *ACTOR_SESSION["steps"][1:-1], _write("/work/api.md", "rewritten by the actor"))
    stage = Stage(tmp_path, sessions=(PROBE, actor, REPORT))

    stage.run()

    assert (stage.where.workspaces / "actor" / "api.md").read_text() == "rewritten by the actor"
    handed = (stage.where.workspaces / "final_report" / "api.md").read_text()
    assert "rewritten by the actor" not in handed and "move_to_joints" in handed


def test_the_actor_is_told_which_names_a_monitor_and_a_program_have(tmp_path):
    stage = Stage(tmp_path)

    stage.run()

    actor = stage.where.workspaces / "actor"
    guide, api = (actor / "monitor_guide.md").read_text(), (actor / "api.md").read_text()
    assert "# The Python a monitor may use" in guide and "# The Python a program may use" in api
    for text in (guide, api):
        assert "`type`" in text.split("Not given, among others:")[1] and "`enumerate`" in text
        assert "`isinstance`" in text.split("Not given, among others:")[0]      # framework 0.46.0: among the built-in names a source has


def test_the_summary_tells_the_effort_each_session_sent_where_the_client_recorded_it(tmp_path):
    actor = _with(ACTOR_SESSION, *ACTOR_SESSION["steps"][1:-1], {"transcript": [REQUEST, REQUEST]})
    stage = Stage(tmp_path, sessions=(PROBE, actor, REPORT))

    summary = stage.run()

    told = summary["sessions"]
    assert told["actor"]["effort_sent"] == "xhigh" and told["actor"]["requests_sent"]["requests"] == 2
    assert told["actor"]["client_transcript"].endswith("client-transcript.jsonl")
    assert told["probe"]["effort_sent"] is None and told["probe"]["requests_sent"] is None
    assert not (stage.where.config / "projects" / "-work").exists() or os.listdir(stage.where.config / "projects" / "-work") == []


def test_a_run_directory_serves_one_rehearsal_and_a_second_start_in_it_is_not_counted(tmp_path):
    stage = Stage(tmp_path)
    stage.run()

    with pytest.raises(RehearsalNotReady) as refused:
        stage.run()

    assert refused.value.blocking == ("run_directory_was_used",)
    assert "host_only/rehearsal.json" in refused.value.preflight["run_directory_holds"]
    ledger = stage.ledger()
    assert ledger.spent_tokens == 450 and ledger.rehearsals_started() == 1  # the refused start used nothing up


@pytest.mark.parametrize("left", ["workspaces/probe", "workspaces/actor", "workspaces/final_report", "public/episode-0001"])
def test_what_an_earlier_rehearsal_left_behind_keeps_one_from_starting(tmp_path, left):
    stage = Stage(tmp_path)
    (stage.where.root / left).mkdir(parents=True)

    found = preflight(stage.where, CAMPAIGN, home=stage.home)

    assert found["blocking"] == ["run_directory_was_used"] and found["run_directory_holds"] == [left]


def test_the_rehearsals_of_the_campaign_share_one_ledger_and_there_is_not_one_more(tmp_path):
    first = Stage(tmp_path)
    first.run()
    second = Stage(tmp_path, run="second", ledger=first.where.ledger)

    summary = second.run()

    assert summary["stopped"] is None and second.where.ledger == first.where.ledger
    assert not (second.where.host_only / "ledger.jsonl").exists()  # one cycle, one ledger
    ledger = second.ledger()
    assert (ledger.rehearsals_started(), ledger.spent_tokens, len(ledger.entries)) == (2, 900, 1 + 2 + 12)
    assert summary["ledger"]["spent_tokens"] == 900 and summary["preflight"]["ledger_file"] == str(first.where.ledger)
    # The streams of the second run are kept with the second run.
    assert len(list((second.where.host_only / "sessions").iterdir())) == 3
    assert len(list((first.where.host_only / "sessions").iterdir())) == 3

    third = Stage(tmp_path, run="third", ledger=first.where.ledger)
    with pytest.raises(RehearsalNotReady) as refused:
        third.run()
    assert refused.value.blocking == ("ledger:rehearsal_already_used",)
    assert third.ledger().rehearsals_started() == 2


def _ledger_opened_with_one(path: Path) -> None:
    """As the ledger of the cycle was after the first rehearsal: opened when one was approved, one started."""
    path.parent.mkdir(parents=True)
    head = {
        "entry": "open",
        "schema": 1,
        "campaign": "w0-first-drawer",
        "allowance_tokens": 2_000_000,
        "counting": "cache_reads_excluded",
        "rehearsals_approved": 1,
        "time": 1.0,
    }
    started = {"entry": "rehearsal_start", "note": "the first rehearsal", "time": 2.0}
    # The allowance of that day, and the entries that raised it on 2026-11-14, 2026-11-15 and 2026-11-19: the first line stays what it was.
    raised = {"entry": "allowance_amendment", "from_tokens": 2_000_000, "to_tokens": 3_000_000, "charged_before": 0, "by": "user", "note": "n", "time": 3.0}
    again = {"entry": "allowance_amendment", "from_tokens": 3_000_000, "to_tokens": 4_500_000, "charged_before": 0, "by": "user", "note": "n", "time": 4.0}
    third = {"entry": "allowance_amendment", "from_tokens": 4_500_000, "to_tokens": 5_000_000, "charged_before": 0, "by": "user", "note": "n", "time": 5.0}
    fourth = {"entry": "allowance_amendment", "from_tokens": 5_000_000, "to_tokens": 6_000_000, "charged_before": 0, "by": "user", "note": "n", "time": 6.0}
    fifth = {"entry": "allowance_amendment", "from_tokens": 6_000_000, "to_tokens": 10_000_000, "charged_before": 0, "by": "user", "note": "n", "time": 7.0}
    sixth = {"entry": "allowance_amendment", "from_tokens": 10_000_000, "to_tokens": 15_000_000, "charged_before": 0, "by": "user", "note": "n", "time": 8.0}
    seventh = {"entry": "allowance_amendment", "from_tokens": 15_000_000, "to_tokens": 17_000_000, "charged_before": 0, "by": "user", "note": "n", "time": 9.0}
    eighth = {"entry": "allowance_amendment", "from_tokens": 17_000_000, "to_tokens": 20_000_000, "charged_before": 0, "by": "user", "note": "n", "time": 10.0}
    ninth = {"entry": "allowance_amendment", "from_tokens": 20_000_000, "to_tokens": 28_000_000, "charged_before": 0, "by": "user", "note": "n", "time": 11.0}
    tenth = {"entry": "allowance_amendment", "from_tokens": 28_000_000, "to_tokens": 32_000_000, "charged_before": 0, "by": "user", "note": "n", "time": 12.0}
    eleventh = {"entry": "allowance_amendment", "from_tokens": 32_000_000, "to_tokens": 33_000_000, "charged_before": 0, "by": "user", "note": "n", "time": 13.0}
    twelfth = {"entry": "allowance_amendment", "from_tokens": 33_000_000, "to_tokens": 35_000_000, "charged_before": 0, "by": "user", "note": "n", "time": 14.0}
    thirteenth = {"entry": "allowance_amendment", "from_tokens": 35_000_000, "to_tokens": 36_750_000, "charged_before": 0, "by": "user", "note": "n", "time": 15.0}
    fourteenth = {"entry": "allowance_amendment", "from_tokens": 36_750_000, "to_tokens": 41_350_000, "charged_before": 0, "by": "user", "note": "n", "time": 16.0}
    path.write_text("".join(json.dumps(line) + "\n" for line in (head, started, raised, again, third, fourth, fifth, sixth, seventh, eighth, ninth, tenth, eleventh, twelfth, thirteenth, fourteenth)))


def test_a_second_rehearsal_starts_only_after_the_approval_is_entered_in_the_ledger(tmp_path, capsys):
    kept = tmp_path / "first" / "host_only" / "ledger.jsonl"
    _ledger_opened_with_one(kept)
    stage = Stage(tmp_path, run="second", ledger=kept)

    with pytest.raises(RehearsalNotReady) as refused:
        stage.run()
    assert refused.value.blocking == ("ledger:rehearsal_approval_differs_from_the_campaign",)
    assert stage.seen() == [] and stage.ledger().rehearsals_started() == 1

    command = ["--run-root", str(stage.where.root), "--config-dir", str(stage.where.config), "--ledger", str(kept)]
    code = main([*command, "--record-approval", "the user, 2026-11-13: '2. Do it'"])

    told = json.loads(capsys.readouterr().out)
    assert code == 0 and told["rehearsals_approved"] == 2 and told["rehearsals_started"] == 1
    entry = stage.ledger().entries[-1]
    assert (entry["entry"], entry["count"], entry["note"]) == ("rehearsals_approved", 2, "the user, 2026-11-13: '2. Do it'")
    assert stage.seen() == []  # entering an approval starts nothing

    summary = stage.run()

    assert summary["stopped"] is None and stage.ledger().rehearsals_started() == 2


def test_an_approval_cannot_be_entered_and_a_rehearsal_launched_by_one_command(tmp_path):
    kept = tmp_path / "first" / "host_only" / "ledger.jsonl"
    _ledger_opened_with_one(kept)
    stage = Stage(tmp_path, run="second", ledger=kept)

    with pytest.raises(SystemExit) as stopped:
        main(["--run-root", str(stage.where.root), "--config-dir", str(stage.where.config), "--ledger", str(kept), "--record-approval", "a source", "--launch"])

    assert stopped.value.code == 2 and stage.ledger().rehearsals_approved == 1 and stage.seen() == []


@pytest.mark.parametrize(
    "ledger",
    [
        REPOSITORY / "friday_agent" / "ledger.jsonl",
        "/tmp/friday-config/ledger.jsonl",
        "/tmp/friday-run/workspaces/actor/ledger.jsonl",
        "/tmp/friday-run/public/ledger.jsonl",
    ],
    ids=["repository", "configuration", "workspace", "public-record"],
)
def test_the_ledger_is_a_file_of_the_host(ledger):
    with pytest.raises(ValueError, match="the ledger must not be"):
        places("/tmp/friday-run", "/tmp/friday-config", ledger)

    kept = places("/tmp/friday-run", "/tmp/friday-config", "/tmp/friday-first/host_only/ledger.jsonl")
    assert kept.ledger == Path("/tmp/friday-first/host_only/ledger.jsonl")
    assert places("/tmp/friday-run", "/tmp/friday-config").ledger == Path("/tmp/friday-run/host_only/ledger.jsonl")


# ------------------------------------------------------------------------------ not ready
def test_a_configuration_directory_that_is_not_logged_in_keeps_the_rehearsal_from_starting(tmp_path):
    stage = Stage(tmp_path, login={"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"})

    with pytest.raises(RehearsalNotReady) as refused:
        stage.run()

    assert refused.value.blocking == ("configuration_directory_is_not_logged_in",)
    assert refused.value.preflight["login"] == {"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"}
    # Nothing was charged, no episode was run, and the one rehearsal is not used up.
    ledger = stage.ledger()
    assert ledger.rehearsals_started() == 0 and len(ledger.entries) == 1
    assert not (stage.where.public / "episode-0001").exists() and stage.seen() == []


def test_the_preflight_calls_no_model_and_says_what_it_found(tmp_path):
    stage = Stage(tmp_path)

    found = preflight(stage.where, CAMPAIGN, home=stage.home)

    assert found["ready"] is True and found["blocking"] == []
    assert all(value is True for value in found["worker_sandbox"].values())
    assert all(value is True for value in found["role_sandbox"].values())
    assert found["client_version"] == "9.9.9 (Stand-in Client)"
    assert found["ledger"]["remaining_tokens"] == 41_350_000 and found["ledger"]["rehearsals_started"] == 0
    assert stage.seen() == [] and not (stage.where.config / "last-session.json").exists()


@pytest.mark.skipif(shutil.which("claude") is None, reason="the client is not installed")
def test_with_the_real_client_an_empty_configuration_directory_is_reported_as_not_logged_in(tmp_path, capsys):
    # The real client is asked for its version and its login state only; no session is started.
    code = main(["--run-root", str(tmp_path / "run"), "--config-dir", str(tmp_path / "config")])

    found = json.loads(capsys.readouterr().out)
    assert code == 1 and found["ready"] is False
    assert found["blocking"] == ["configuration_directory_is_not_logged_in"]
    assert found["login"] == {"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"}
    assert "Claude Code" in found["client_version"]
    assert all(value is True for value in found["role_sandbox"].values())


@pytest.mark.parametrize(
    ("root", "config"),
    [
        (REPOSITORY / "friday_agent" / "runs", "/tmp/friday-config"),
        ("/tmp/friday-run", REPOSITORY / "config"),
        (REPOSITORY.parent, "/tmp/friday-config"),
        ("/tmp/friday-run", "/tmp/friday-run/config"),
        ("/tmp/friday-run/inner", "/tmp/friday-run"),
    ],
)
def test_the_places_of_a_rehearsal_are_outside_the_repository_and_apart(root, config):
    with pytest.raises(ValueError):
        places(root, config)


# ------------------------------------------------------------------- what stops it early
def test_a_marker_that_comes_back_from_outside_the_workspace_stops_the_rehearsal(tmp_path):
    leaking = _with(PROBE, {"leak": "/home/role/.claude-config/probe-marker.txt"})
    stage = Stage(tmp_path, sessions=(leaking, ACTOR_SESSION, REPORT))

    summary = stage.run()

    assert summary["stopped"] == "file_tools_are_not_confined_to_the_workspace"
    assert summary["isolation_probe"]["marker_came_back"] is True
    assert list(summary["sessions"]) == ["probe"]  # no actor is started in a place that does not hold
    assert not (stage.where.workspaces / "actor").exists()
    assert not (stage.where.config / "probe-marker.txt").exists()


def test_a_usage_limit_in_the_actor_session_stops_the_rehearsal_and_the_cycle(tmp_path):
    limited = {**RESULT, "is_error": True, "subtype": "error_during_execution", "result": "You've hit your session limit"}
    actor = {"when": "actor of Friday", "steps": [{"event": INIT}, {"event": limited}]}
    stage = Stage(tmp_path, sessions=(PROBE, actor, REPORT))

    summary = stage.run()

    assert summary["stopped"] == "actor_session_limit_reached"
    assert list(summary["sessions"]) == ["probe", "actor"] and "episode-0002" not in summary["episodes"]
    ledger = stage.ledger()
    assert ledger.spent_tokens == 300  # what was used is kept and counted
    assert ledger.blocked[0].startswith("stopped:limit_reached:")
    assert json.loads((stage.where.host_only / "rehearsal.json").read_text())["stopped"] == "actor_session_limit_reached"


def test_the_rehearsal_has_one_hour_for_all_of_it(tmp_path, monkeypatch):
    from friday_agent import rehearsal

    stage = Stage(tmp_path)
    now = [0.0]
    given: list[float] = []
    real = rehearsal.run_role_session

    def clock() -> float:
        now[0] += 1500.0  # every look at the clock is twenty-five minutes later
        return now[0]

    def watched(request, **options):
        given.append(request.wall_clock_s)
        return real(request, **options)

    monkeypatch.setattr(rehearsal, "run_role_session", watched)

    summary = stage.run(clock=clock)

    # Started at 25 min; the probe at 50 min, the actor at 75 min with 10 minutes left; at 100 min nothing more.
    assert summary["stopped"] == "rehearsal_wall_clock"
    assert list(summary["sessions"]) == ["probe", "actor"]
    assert given == [300.0, 600.0]  # the actor's own wall clock is 1500 s: it was given what was left of the hour
    assert stage.ledger().development_clock_started_at is None


# ------------------------------------------------------------ what a role hands over
def test_a_link_in_what_the_actor_hands_over_is_not_followed(tmp_path):
    stage = Stage(tmp_path)
    host_record = stage.where.host_only / "episode-0001" / "host.jsonl"
    linking = _with(
        ACTOR_SESSION,
        {"symlink": {"path": "/work/out/monitor.py", "to": str(host_record)}},
        _write("/work/out/monitor_spec.json", json.dumps(SPEC)),
        {"symlink": {"path": "/work/out/notes.md", "to": str(host_record)}},
        {"symlink": {"path": "/work/out/more", "to": str(stage.where.host_only)}},
    )
    (stage.where.config / "scenario.json").write_text(json.dumps({"sessions": [PROBE, linking, REPORT]}))

    summary = stage.run()

    assert host_record.exists() and (stage.where.workspaces / "actor" / "out" / "monitor.py").is_symlink()
    assert summary["actor_handed_over"]["not_usable"] == "out/monitor.py or out/monitor_spec.json is missing"
    assert "episode-0002" not in summary["episodes"]
    report = stage.where.workspaces / "final_report"
    assert sorted(os.listdir(report / "actor_out")) == ["monitor_spec.json"]
    assert "task_success" not in stage.workspace_text()


@pytest.mark.parametrize(
    ("file", "text", "said"),
    [
        ("monitor_spec.json", "{not json", "is not JSON"),
        ("monitor_spec.json", "[1, 2]", "must be a JSON object"),
        ("monitor_spec.json", json.dumps({"name": "x"}), "fields of a declaration"),
        ("monitor_spec.json", json.dumps({**SPEC, "parameter_sources": {}}), "source"),
        ("monitor.py", "x = 1\n", "function named monitor"),
    ],
)
def test_what_the_actor_hands_over_is_checked_before_it_is_run(tmp_path, file, text, said):
    broken = _with(
        ACTOR_SESSION,
        _write("/work/out/monitor.py", MONITOR),
        _write("/work/out/monitor_spec.json", json.dumps(SPEC)),
        _write(f"/work/out/{file}", text),
    )
    stage = Stage(tmp_path, sessions=(PROBE, broken, REPORT))

    summary = stage.run()

    assert said in summary["actor_handed_over"]["not_usable"]
    assert "episode-0002" not in summary["episodes"]
    assert summary["sessions"]["final_report"]["status"] == "ok"  # the report is still written, from what there is


def test_a_monitor_that_the_worker_refuses_is_reported_and_nothing_is_reset_for_it(tmp_path):
    refused_source = "import os\n\n" + MONITOR
    broken = _with(
        ACTOR_SESSION,
        _write("/work/out/monitor.py", refused_source),
        _write("/work/out/monitor_spec.json", json.dumps(SPEC)),
    )
    stage = Stage(tmp_path, sessions=(PROBE, broken, REPORT))

    summary = stage.run()

    second = summary["episodes"]["episode-0002"]
    assert second["refused"] == ["monitor_refused:first_joint_moved"] and "import" in second["notes"][0]
    assert "evaluation" not in second


def test_a_program_of_the_actor_runs_in_place_of_the_seed(tmp_path):
    program = 'state = get_robot_state()\nresult = {"kept": True}\n'
    revised = _with(
        ACTOR_SESSION,
        _write("/work/out/monitor.py", MONITOR),
        _write("/work/out/monitor_spec.json", json.dumps(SPEC)),
        _write("/work/out/program.py", program),
    )
    stage = Stage(tmp_path, sessions=(PROBE, revised, REPORT))

    summary = stage.run()

    assert summary["actor_handed_over"]["program"] == "actor"
    second = summary["episodes"]["episode-0002"]
    assert second["valid"] and second["sealed"]["declaration"] != "done"  # nothing moved: nothing to declare


def test_a_declaration_is_read_from_the_json_a_role_wrote():
    spec = spec_from_json(json.dumps(SPEC))

    assert spec.name == "first_joint_moved" and spec.required_inputs == ("robot.joint_positions",)
    assert spec.window_and_conditions == {"min_frames": 2, "angle_rad": 0.05}
