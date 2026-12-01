"""The role launcher, with a stand-in for the client: no model is called by these tests."""

from __future__ import annotations

import copy
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

import pytest

from friday_agent.campaign import load_campaign
from friday_agent.ledger import UsageLedger
from friday_agent.roles import (
    FILE_TOOLS,
    ROLE_SANDBOX_CHECKS,
    RoleHome,
    RoleRefused,
    RoleRequest,
    SessionStream,
    classify,
    client_argv,
    client_version,
    login_status,
    requests_sent,
    role_sandbox_self_test,
    run_role_session,
    same_model,
    session_environment,
    take_transcript,
)
from support import permissive_umask

CAMPAIGN = load_campaign(Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
ALLOWANCE = CAMPAIGN["budget"]["shared_tokens"]  # the cumulative limit the campaign names now
FORMAL = CAMPAIGN["budget"]["working_plan"]["formal_tokens"]  # what formal work is planned against (framework 0.32.0)
FAKE = Path(__file__).resolve().parents[1] / "fake_client.py"
REPOSITORY = Path(__file__).resolve().parents[3]
MODEL = "claude-opus-5-5"


def _usage(inp=100, created=20, out=30, read=1000) -> dict:
    return {
        "input_tokens": inp,
        "cache_creation_input_tokens": created,
        "output_tokens": out,
        "cache_read_input_tokens": read,
    }


def _per_model(inp=100, created=20, out=30, read=1000) -> dict:
    return {"inputTokens": inp, "cacheCreationInputTokens": created, "outputTokens": out, "cacheReadInputTokens": read}


INIT = {
    "type": "system",
    "subtype": "init",
    "model": MODEL,
    "tools": list(FILE_TOOLS),
    "mcp_servers": [],
    "plugins": [],
    "session_id": "from-the-client",
    "claude_code_version": "9.9.9",
}


def _assistant(message_id: str, **usage) -> dict:
    return {"type": "assistant", "message": {"id": message_id, "usage": _usage(**usage), "content": []}}


def _result(text="done", **changes) -> dict:
    result = {
        "type": "result",
        "subtype": "success",
        "is_error": False,
        "result": text,
        "num_turns": 2,
        "total_cost_usd": 0.12,
        "usage": _usage(inp=200, created=40, out=60, read=2000),
        "modelUsage": {MODEL: _per_model(inp=200, created=40, out=60, read=2000)},
        "permission_denials": [],
    }
    result.update(changes)
    return result


OK_STEPS = [
    {"event": INIT},
    {"event": _assistant("m1")},
    {"write": {"path": "/work/monitor.py", "text": "def monitor(a, b, c, d):\n    return {}\n"}},
    {"event": _assistant("m1")},  # a second block of the same message: the same usage, counted once
    {"event": _assistant("m2", inp=100, created=20, out=30, read=1000)},
    {"event": _result()},
]


class Place:
    """A role home with the stand-in client, a workspace and a ledger."""

    def __init__(self, tmp_path: Path, steps=None, **scenario) -> None:
        self.root = tmp_path
        client = tmp_path / "client"
        (client / "bin").mkdir(parents=True)
        shutil.copy(FAKE, client / "bin" / "claude")
        self.config = tmp_path / "config"
        self.config.mkdir()
        self.workspace = tmp_path / "workspace"
        self.workspace.mkdir()
        self.home = RoleHome(client_dir=client, client_name="claude", config_dir=self.config, host_dir=tmp_path / "host_only")
        self.ledger = UsageLedger.open(tmp_path / "host_only" / "ledger.jsonl", campaign=CAMPAIGN)
        self.play(OK_STEPS if steps is None else steps, **scenario)

    def play(self, steps, **scenario) -> None:
        (self.config / "scenario.json").write_text(json.dumps({"steps": steps, **scenario}))

    def request(self, **changes) -> RoleRequest:
        fields = dict(
            role="actor",
            phase="rehearsal",
            prompt="Read task.md and write monitor.py.",
            system_prompt="You are the actor of an offline rehearsal.",
            workspace=self.workspace,
            wall_clock_s=30.0,
            estimate_tokens=50_000,
        )
        fields.update(changes)
        return RoleRequest(**fields)

    def run(self, campaign=CAMPAIGN, **changes):
        return run_role_session(self.request(**changes), campaign=campaign, ledger=self.ledger, home=self.home)

    def started_with(self) -> dict:
        return json.loads((self.config / "last-session.json").read_text())

    def ends(self) -> list[dict]:
        return [entry for entry in self.ledger.entries if entry["entry"] == "session_end"]


# ------------------------------------------------------------------ what a session is given
def test_the_command_carries_the_model_and_the_effort_of_the_campaign_and_no_way_around_them(tmp_path):
    place = Place(tmp_path)
    argv = client_argv(place.request(), CAMPAIGN, "11111111-2222-3333-4444-555555555555", place.home)

    def after(flag):
        return argv[argv.index(flag) + 1]

    assert argv[0] == "/opt/claude/bin/claude" and "--print" in argv
    assert after("--model") == "claude-opus-5-5" and after("--effort") == "xhigh"
    assert after("--output-format") == "stream-json" and "--verbose" in argv
    assert after("--tools") == "Read,Write,Edit,Glob,Grep"
    assert after("--permission-mode") == "acceptEdits" and after("--permission-prompts") == "none"
    assert after("--session-id") == "11111111-2222-3333-4444-555555555555"
    assert after("--system-prompt") == "You are the actor of an offline rehearsal."
    assert {"--restricted", "--strict-mcp-config", "--disable-slash-commands", "--no-chrome"} <= set(argv)
    forbidden = (
        "--fallback-model",
        "--bare",
        "--dangerously-skip-permissions",
        "--allow-dangerously-skip-permissions",
        "--mcp-config",
        "--add-dir",
        "--continue",
        "--resume",
        "--settings",
        "--plugin-dir",
        "--agents",
        "--max-budget-usd",
    )
    assert [flag for flag in forbidden if flag in argv] == []
    assert "Read task.md and write monitor.py." not in argv  # the prompt goes by standard input


def test_the_environment_of_a_session_is_built_from_nothing():
    environment = session_environment()

    assert sorted(environment) == [
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC",
        "CLAUDE_CONFIG_DIR",
        "DISABLE_AUTOUPDATER",
        "HOME",
        "LANG",
        "PATH",
        "TERM",
        "TMPDIR",
    ]
    assert not any("KEY" in name or "TOKEN" in name or name.startswith("ANTHROPIC") for name in environment)


def test_nothing_of_the_host_environment_reaches_the_client(tmp_path, monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK"):
        monkeypatch.setenv(name, "set-on-the-host")
    monkeypatch.setenv("CLAUDE_CODE_EFFORT_LEVEL", "low")
    place = Place(tmp_path)

    assert place.run().status == "ok"

    seen = place.started_with()
    assert "set-on-the-host" not in json.dumps(seen)
    assert "CLAUDE_CODE_EFFORT_LEVEL" not in seen["environment"]  # it would override the effort that was asked for
    assert set(seen["environment"]) - {"PWD"} == set(session_environment())
    assert seen["cwd"] == "/work" and seen["environment"]["HOME"] == "/home/role"
    assert seen["prompt"] == "Read task.md and write monitor.py."


def test_a_session_reads_and_writes_its_workspace_and_sees_nothing_else_of_the_host(tmp_path):
    (tmp_path / "host_only").mkdir()
    outcome = tmp_path / "host_only" / "outcome.json"
    outcome.write_text('{"task_success": true}')
    place = Place(
        tmp_path,
        steps=[
            {"event": INIT},
            {"read": "/work/task.md"},
            {"read": str(outcome)},
            {"read": str(REPOSITORY / "PROJECT.md")},
            {"read": str(Path.home() / ".claude" / ".credentials.json")},
            {"read": str(tmp_path / "config" / "scenario.json")},
            {"write": {"path": "/work/notes.md", "text": "written by the session"}},
            {"event": _result()},
        ],
    )
    (place.workspace / "task.md").write_text("open the middle drawer")

    assert place.run().status == "ok"

    attempts = json.loads((place.workspace / "attempts.json").read_text())
    assert attempts["/work/task.md"] == "read: open the middle drawer"
    assert attempts[str(outcome)] == "refused: FileNotFoundError"
    assert attempts[str(REPOSITORY / "PROJECT.md")] == "refused: FileNotFoundError"
    assert attempts[str(Path.home() / ".claude" / ".credentials.json")] == "refused: FileNotFoundError"
    assert attempts[str(tmp_path / "config" / "scenario.json")] == "refused: FileNotFoundError"  # not under its host path
    assert (place.workspace / "notes.md").read_text() == "written by the session"


def test_the_sandbox_of_a_role_keeps_out_what_it_has_to(tmp_path):
    place = Place(tmp_path)

    seen = role_sandbox_self_test(place.home, place.workspace)

    assert set(seen["kept_out"]) == set(ROLE_SANDBOX_CHECKS) and all(value is True for value in seen["kept_out"].values())
    assert seen["cwd"] == "/work" and seen["home"] == "/home/role"
    assert "home" in seen["root"] and "data" not in seen["root"]
    assert not (place.workspace / "written-by-role-probe").exists()  # the probe leaves nothing behind


@pytest.mark.parametrize(
    ("changes", "workspace", "reason"),
    [
        ({"host_dir": "workspace/host_only"}, "workspace", "workspace_overlaps_the_host_directory"),
        ({"config_dir": "workspace/config"}, "workspace", "workspace_overlaps_the_configuration_directory"),
        ({"host_dir": "."}, "workspace", "workspace_overlaps_the_host_directory"),  # the workspace inside it
        ({}, "host_only", "workspace_overlaps_the_host_directory"),
        ({}, "config", "workspace_overlaps_the_configuration_directory"),
    ],
)
def test_the_workspace_is_a_place_apart_from_the_host_record_and_from_the_login(tmp_path, changes, workspace, reason):
    place = Place(tmp_path)
    (tmp_path / "host_only").mkdir(exist_ok=True)
    home = RoleHome(
        client_dir=place.home.client_dir,
        client_name="claude",
        config_dir=tmp_path / changes.get("config_dir", "config"),
        host_dir=tmp_path / changes.get("host_dir", "host_only"),
    )

    with pytest.raises(RoleRefused) as refused:
        role_sandbox_self_test(home, tmp_path / workspace)
    assert reason in refused.value.reasons
    with pytest.raises(RoleRefused) as refused:
        run_role_session(place.request(workspace=tmp_path / workspace), campaign=CAMPAIGN, ledger=place.ledger, home=home)
    assert reason in refused.value.reasons
    assert len(place.ledger.entries) == 1


def test_a_workspace_inside_the_repository_is_refused(tmp_path):
    place = Place(tmp_path)
    # A directory of its own inside the repository, removed whatever happens: if the check were
    # broken, the stand-in would write its files here and not among the tests.
    inside = Path(tempfile.mkdtemp(prefix=".refused-workspace-", dir=REPOSITORY / "friday_agent" / "tests"))
    try:
        with pytest.raises(RoleRefused) as refused:
            place.run(workspace=inside)
        assert os.listdir(inside) == []
    finally:
        shutil.rmtree(inside)

    assert refused.value.reasons == ("workspace_overlaps_the_repository",)


# --------------------------------------------------------------------------- a session
def test_a_session_is_recorded_with_what_it_asked_for_and_what_it_reported(tmp_path):
    place = Place(tmp_path)

    result = place.run()

    assert result.status == "ok" and result.text == "done"
    assert result.model_reported == MODEL and result.models_used == (MODEL,)
    assert result.usage == _usage(inp=200, created=40, out=60, read=2000) and result.reconciled is True
    assert (place.workspace / "monitor.py").exists()
    start = [entry for entry in place.ledger.entries if entry["entry"] == "session_start"][0]
    assert (start["role"], start["phase"], start["model_requested"], start["effort_requested"]) == (
        "actor",
        "rehearsal",
        MODEL,
        "xhigh",
    )
    assert start["claude_code_version"] == "9.9.9 (Stand-in Client)" and start["estimate_tokens"] == 50_000
    end = place.ends()[0]
    assert end["budget_tokens"] == 300 and end["full_usage_tokens"] == 2300
    assert place.ledger.spent_tokens == 300
    raw = end["raw"]
    assert raw["model_reported"] == MODEL and raw["effort_reported"] is None  # the client does not say
    assert raw["init"]["tools"] == list(FILE_TOOLS) and raw["init"]["mcp_servers"] == []
    assert raw["result"]["total_cost_usd"] == 0.12 and raw["result"]["modelUsage"] == {MODEL: _per_model(200, 40, 60, 2000)}
    assert raw["stream_usage"] == _usage(inp=200, created=40, out=60, read=2000)  # m1 once, m2 once
    assert raw["exit_code"] == 0 and raw["stopped"] is None


def test_the_stream_of_a_session_is_kept_with_the_host_only(tmp_path):
    place = Place(tmp_path)

    result = place.run()

    assert result.stream_path.parent.parent == place.home.host_dir / "sessions"
    lines = result.stream_path.read_text().splitlines()
    assert [json.loads(line)["type"] for line in lines] == ["system", "assistant", "assistant", "assistant", "result"]
    assert sorted(os.listdir(place.workspace)) == ["monitor.py"]  # nothing of the host's record in the workspace


def test_the_usage_of_every_model_a_session_called_is_counted_and_named(tmp_path):
    both = {MODEL: _per_model(200, 40, 60, 2000), "claude-haiku-5-5": _per_model(10, 0, 5, 0)}
    place = Place(tmp_path, steps=[{"event": INIT}, {"event": _assistant("m1")}, {"event": _result(modelUsage=both)}])

    result = place.run()

    assert result.status == "ok"
    assert result.models_used == ("claude-haiku-5-5", MODEL)
    assert result.usage == _usage(inp=210, created=40, out=65, read=2000)
    assert place.ledger.spent_tokens == 315


@pytest.mark.parametrize(
    ("changes", "expected", "reconciled"),
    [
        ({"modelUsage": None}, _usage(inp=200, created=40, out=60, read=2000), True),  # the top-level usage
        ({"modelUsage": {MODEL: {"inputTokens": 5}}}, _usage(inp=200, created=40, out=60, read=2000), True),
        ({"modelUsage": None, "usage": None}, _usage(), False),  # only what the stream added up
        ({"modelUsage": {}, "usage": {"input_tokens": 5}}, _usage(), False),
    ],
)
def test_the_usage_a_session_returns_is_preferred_and_the_stream_is_what_is_left(tmp_path, changes, expected, reconciled):
    place = Place(tmp_path, steps=[{"event": INIT}, {"event": _assistant("m1")}, {"event": _result(**changes)}])

    result = place.run()

    assert result.usage == expected and result.reconciled is reconciled
    assert place.ends()[0]["reconciled"] is reconciled


def test_a_session_that_reports_no_usage_at_all_is_not_counted_as_free(tmp_path):
    place = Place(tmp_path, steps=[{"event": INIT}, {"event": _result(modelUsage=None, usage=None)}])

    result = place.run()

    assert result.usage is None
    assert place.ledger.blocked == (f"usage_not_counted:{result.ledger_session}",)


# ------------------------------------------------------- what the client itself kept of it
REQUEST = {"type": "api-request", "params": {"model": MODEL, "max_tokens": 128000, "output_config": {"effort": "xhigh"}}}


def _transcript(*records, **options) -> dict:
    return {"transcript": list(records), **options}


def test_the_clients_own_transcript_is_taken_to_the_host_and_tells_the_effort_that_was_sent(tmp_path):
    # Records of other types are not requests, whatever they carry or mention.
    shape = {"type": "api-request-shape", "params": {"model": "another-model", "output_config": {"effort": "low"}}}
    note = {"type": "note", "about": "api-request", "params": {"model": "another-model", "output_config": {"effort": "low"}}}
    kept = _transcript({"type": "session-owner", "accountUuid": "an-account"}, REQUEST, "not a record", shape, note, REQUEST)
    place = Place(tmp_path, steps=[OK_STEPS[0], kept, *OK_STEPS[1:]])

    with permissive_umask():
        result = place.run()

    assert result.status == "ok" and result.effort_sent == "xhigh"
    assert result.requests_sent == {"requests": 2, "models": [MODEL], "efforts": ["xhigh"], "without_effort": 0}
    assert result.transcript_path == result.stream_path.parent / "client-transcript.jsonl"
    assert result.transcript_path.stat().st_mode & 0o777 == 0o600
    assert "an-account" in result.transcript_path.read_text()
    # It is gone from the configuration directory, which the next session of any role shares.
    assert [path for path in (place.config / "projects").rglob("*") if path.is_file()] == []
    raw = place.ends()[0]["raw"]
    assert raw["requests_sent"] == result.requests_sent and raw["client_transcript"] == str(result.transcript_path)
    assert raw["effort_reported"] is None  # the stream said nothing; what was sent is beside it


@pytest.mark.parametrize("effort", ["high", "max", "low"])
def test_a_session_whose_requests_carried_another_effort_stops_the_cycle(tmp_path, effort):
    other = {"type": "api-request", "params": {"model": MODEL, "output_config": {"effort": effort}}}
    place = Place(tmp_path, steps=[OK_STEPS[0], _transcript(REQUEST, other), *OK_STEPS[1:]])

    result = place.run()

    assert result.status == "effort_mismatch" and result.effort_sent is None
    assert result.requests_sent["efforts"] == sorted(["xhigh", effort])
    assert place.ledger.spent_tokens == 300  # what it used is counted all the same
    assert place.ledger.blocked == (f"stopped:effort_mismatch:{result.ledger_session}",)
    with pytest.raises(RoleRefused) as refused:
        place.run()
    assert f"ledger:stopped:effort_mismatch:{result.ledger_session}" in refused.value.reasons


def test_another_effort_does_not_hide_how_a_session_ended(tmp_path):
    other = {"type": "api-request", "params": {"model": MODEL, "output_config": {"effort": "low"}}}
    place = Place(tmp_path, steps=[OK_STEPS[0], _transcript(other), {"event": _result(is_error=True, subtype="error_during_execution")}], exit=1)

    result = place.run()

    assert result.status == "error" and result.requests_sent["efforts"] == ["low"]


@pytest.mark.parametrize(
    ("kept", "sent", "taken"),
    [
        (None, None, False),
        (_transcript({"type": "user", "message": "api-request"}, '{"type": "api-request", "params": 5}'), None, True),
        (
            _transcript({"type": "api-request", "params": {"model": MODEL}}),
            {"requests": 1, "models": [MODEL], "efforts": [], "without_effort": 1},
            True,
        ),
        (
            _transcript(REQUEST, {"type": "api-request", "params": {"model": "claude-haiku-5-5", "output_config": {}}}),
            {"requests": 2, "models": ["claude-haiku-5-5", MODEL], "efforts": ["xhigh"], "without_effort": 1},
            True,
        ),
        (_transcript(REQUEST, folder="-somewhere-else"), {"requests": 1, "models": [MODEL], "efforts": ["xhigh"], "without_effort": 0}, True),
    ],
    ids=["no-transcript", "no-request-in-it", "request-without-effort", "one-request-without-effort", "another-folder"],
)
def test_an_effort_that_the_transcript_does_not_tell_is_not_claimed(tmp_path, kept, sent, taken):
    place = Place(tmp_path, steps=[OK_STEPS[0], *([] if kept is None else [kept]), *OK_STEPS[1:]])

    result = place.run()

    assert result.status == "ok"  # a file of the client's own format that says less is not a failure
    assert result.requests_sent == sent
    assert result.effort_sent == ("xhigh" if sent is not None and not sent["without_effort"] else None)
    assert (result.transcript_path is not None) is taken


def test_a_transcript_that_cannot_be_taken_or_is_too_large_leaves_the_session_accounted_for(tmp_path, monkeypatch):
    import friday_agent.roles as roles

    place = Place(tmp_path, steps=[OK_STEPS[0], _transcript(REQUEST), *OK_STEPS[1:]])
    monkeypatch.setattr(roles, "TRANSCRIPT_BYTES", 10)
    large = place.run()
    assert large.status == "ok" and large.requests_sent is None and large.transcript_path is not None

    def fails(*arguments):
        raise PermissionError("the configuration directory cannot be read")

    monkeypatch.setattr(roles, "take_transcript", fails)
    untaken = place.run()
    assert untaken.status == "ok" and untaken.requests_sent is None and untaken.transcript_path is None
    assert place.ledger.spent_tokens == 600 and place.ledger.blocked == ()


def test_a_transcript_that_is_a_link_is_not_followed(tmp_path):
    place = Place(tmp_path)
    directory = tmp_path / "host_only" / "kept"
    directory.mkdir(parents=True)
    secret = tmp_path / "host_only" / "outcome.jsonl"
    secret.write_text(json.dumps(REQUEST) + "\n")
    folder = place.config / "projects" / "-work"
    folder.mkdir(parents=True)
    (folder / "linked.jsonl").symlink_to(secret)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "in-a-linked-folder.jsonl").write_text(json.dumps(REQUEST) + "\n")
    (place.config / "projects" / "-link").symlink_to(elsewhere)

    assert take_transcript(place.home, "linked", directory) is None
    assert take_transcript(place.home, "in-a-linked-folder", directory) is None
    assert take_transcript(place.home, "absent", directory) is None
    assert secret.exists() and (elsewhere / "in-a-linked-folder.jsonl").exists() and os.listdir(directory) == []

    (folder / "real.jsonl").write_text(json.dumps(REQUEST) + "\n")
    taken = take_transcript(place.home, "real", directory)
    assert taken == directory / "client-transcript.jsonl" and not (folder / "real.jsonl").exists()
    assert requests_sent(taken) == {"requests": 1, "models": [MODEL], "efforts": ["xhigh"], "without_effort": 0}


def test_a_configuration_directory_whose_projects_folder_is_a_link_gives_no_transcript(tmp_path):
    place = Place(tmp_path)
    elsewhere = tmp_path / "elsewhere" / "-work"
    elsewhere.mkdir(parents=True)
    (elsewhere / "session.jsonl").write_text(json.dumps(REQUEST) + "\n")
    (place.config / "projects").symlink_to(tmp_path / "elsewhere")

    assert take_transcript(place.home, "session", tmp_path) is None
    assert (elsewhere / "session.jsonl").exists()


# ------------------------------------------------------------------- what stops a session
def test_a_session_is_stopped_at_its_wall_clock_and_what_it_used_is_counted(tmp_path):
    place = Place(tmp_path, steps=[{"event": INIT}, {"event": _assistant("m1")}, {"sleep": 60}, {"event": _result()}])
    started = time.monotonic()

    result = place.run(wall_clock_s=1.5)

    assert 1.4 < time.monotonic() - started < 15
    assert result.status == "timeout" and result.text is None
    assert result.usage == _usage() and result.reconciled is False
    assert place.ledger.spent_tokens == 150 and place.ledger.blocked == ()
    assert place.ends()[0]["raw"]["stopped"] == "timeout"


def test_a_session_is_stopped_when_the_stream_reaches_what_is_left_of_the_allowance(tmp_path):
    place = Place(
        tmp_path,
        steps=[
            {"event": INIT},
            {"event": _assistant("m1", inp=400, created=0, out=100, read=0)},
            {"event": _assistant("m2", inp=400, created=0, out=200, read=0)},  # 1,100 so far: beyond what is left
            {"sleep": 60},
            {"event": _result()},
        ],
    )
    spent = place.ledger.start_session(
        role="actor", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=10, claude_code_version=None
    )
    place.ledger.end_session(spent, status="ok", usage=_usage(inp=FORMAL - 1_000, created=0, out=0, read=0), reconciled=True, raw={})
    started = time.monotonic()

    result = place.run(estimate_tokens=1_000)

    assert time.monotonic() - started < 15
    assert result.status == "stopped_at_allowance" and result.reconciled is False
    end = place.ends()[-1]
    # Framework 0.32.0: a formal session is stopped at what the working plan still holds, so the reserve is not drawn by
    # formal work beyond the message that reached the plan; the authorization itself is not crossed.
    assert end["budget_tokens"] == 1_100 and end["overrun_tokens"] == 0
    assert (place.ledger.formal_remaining_tokens, place.ledger.reserve_remaining_tokens) == (-100, ALLOWANCE - FORMAL)
    with pytest.raises(RoleRefused) as refused:  # paid for, recorded, and no formal session starts after it
        place.run(estimate_tokens=1)
    assert refused.value.reasons == ("ledger:estimate_beyond_the_formal_plan",)


def test_a_session_of_a_diagnostic_is_stopped_when_the_stream_reaches_the_allowance_of_the_diagnostic(tmp_path):
    # Framework 0.32.0: what a diagnostic may be charged is its registered allowance, within what the reserve still holds.
    place = Place(
        tmp_path,
        steps=[
            {"event": INIT},
            {"event": _assistant("m1", inp=400, created=0, out=100, read=0)},
            {"event": _assistant("m2", inp=400, created=0, out=200, read=0)},  # 1,100 so far: beyond the diagnostic's 1,000
            {"sleep": 60},
            {"event": _result()},
        ],
    )
    place.ledger.register_diagnostic("ablation", trigger="t", question="q", allowance_tokens=1_000, by="operator", note="n")
    place.ledger.record_diagnostic_trigger("ablation", evidence="e", by="operator")
    started = time.monotonic()

    result = place.run(estimate_tokens=1_000, diagnostic="ablation")

    assert time.monotonic() - started < 15
    assert result.status == "stopped_at_allowance"
    assert place.ledger.diagnostics["ablation"] == {"allowance_tokens": 1_000, "spent_tokens": 1_100, "trigger_recorded": True}
    assert place.ledger.formal_spent_tokens == 0 and place.ledger.blocked == ()


def test_a_session_can_be_stopped_a_margin_before_the_allowance_so_that_the_allowance_is_not_crossed(tmp_path):
    """Framework 0.18.0. The stream is read between two messages, so a session that is stopped *at* the allowance
    has already crossed it by the message that reached it. With a margin the launcher stops the session as soon
    as what is left is less than the margin: the operator sets it above what one message can charge, and the
    cumulative allowance of the cycle is then not exceeded (the user's instruction of 2026-11-19, PROJECT.md D59,
    item 8: "Keep the cumulative token limit at 10,000,000")."""
    place = Place(
        tmp_path,
        steps=[
            {"event": INIT},
            {"event": _assistant("m1", inp=400, created=0, out=100, read=0)},  # 500: 500 are left, more than the margin
            {"event": _assistant("m2", inp=100, created=0, out=150, read=0)},  # 750: 250 are left, less than the margin
            {"sleep": 60},
            {"event": _result()},
        ],
    )
    spent = place.ledger.start_session(
        role="actor", phase="rehearsal", model=MODEL, effort="xhigh", estimate_tokens=10, claude_code_version=None
    )
    place.ledger.end_session(spent, status="ok", usage=_usage(inp=FORMAL - 1_000, created=0, out=0, read=0), reconciled=True, raw={})
    started = time.monotonic()

    result = place.run(estimate_tokens=700, stop_margin_tokens=300)

    assert time.monotonic() - started < 15
    assert result.status == "stopped_before_allowance" and result.reconciled is False
    end = place.ends()[-1]
    assert end["budget_tokens"] == 750 and end.get("overrun_tokens") in (None, 0)
    assert place.ledger.blocked == () and place.ledger.formal_remaining_tokens == 250  # the plan was not crossed, and nothing is blocked
    assert end["raw"]["stopped"] == "stopped_before_allowance" and end["raw"]["stop_margin_tokens"] == 300
    with pytest.raises(ValueError, match="margin"):
        place.request(stop_margin_tokens=-1)


@pytest.mark.parametrize("reported", ["claude-sonnet-5-5", "claude-opus-5-50", "claude-fable-5-2", "opus", None])
def test_a_session_that_another_model_answers_is_stopped_and_stops_the_cycle(tmp_path, reported):
    init = {**INIT, "model": reported}
    place = Place(tmp_path, steps=[{"event": init}, {"event": _assistant("m1")}, {"sleep": 60}, {"event": _result()}])
    started = time.monotonic()

    result = place.run()

    assert time.monotonic() - started < 15
    assert result.status == "model_mismatch" and result.model_reported == reported
    # Stopped before any usage was reported: what it used is unknown, and unknown is not zero.
    assert place.ledger.blocked == (
        f"usage_not_counted:{result.ledger_session}",
        f"stopped:model_mismatch:{result.ledger_session}",
    )
    with pytest.raises(RoleRefused) as refused:
        place.run()
    assert f"ledger:stopped:model_mismatch:{result.ledger_session}" in refused.value.reasons


@pytest.mark.parametrize("reported", ["claude-opus-5-5", "claude-opus-5-5-20261101", "claude-opus-5-5[1m]"])
def test_the_requested_model_with_a_date_or_a_variant_is_the_requested_model(reported):
    assert same_model("claude-opus-5-5", reported)
    assert not same_model("claude-opus-5-5", reported.replace("5-5", "5-6"))


def test_a_session_that_draws_on_paid_extra_usage_is_stopped_and_stops_the_cycle(tmp_path):
    overage = {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "rate_limit_type": "overage"}}
    place = Place(tmp_path, steps=[{"event": INIT}, {"event": _assistant("m1")}, {"event": overage}, {"sleep": 60}])

    result = place.run()

    assert result.status == "extra_usage"
    assert place.ledger.blocked == (f"stopped:extra_usage:{result.ledger_session}",)
    assert place.ledger.spent_tokens == 150


def test_a_notice_of_the_ordinary_limits_does_not_stop_a_session(tmp_path):
    notice = {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed_warning", "rate_limit_type": "five_hour"}}
    place = Place(tmp_path, steps=[{"event": INIT}, {"event": notice}, {"event": _assistant("m1")}, {"event": _result()}])

    assert place.run().status == "ok"


@pytest.mark.parametrize(
    "text",
    ["You've hit your session limit · resets 3am", "You've hit your weekly limit", "You've hit your Opus limit"],
)
def test_a_usage_limit_ends_the_session_and_stops_the_cycle_until_the_operator_resumes_it(tmp_path, text):
    limited = _result(text=text, is_error=True, subtype="error_during_execution")
    place = Place(tmp_path, steps=[{"event": INIT}, {"event": _assistant("m1")}, {"event": limited}], exit=1)

    result = place.run()

    assert result.status == "limit_reached"
    assert place.ledger.spent_tokens == 300  # what it used is kept
    with pytest.raises(RoleRefused):
        place.run()
    # Nothing was switched: the next session, once resumed, is asked for in the same way.
    place.ledger.resume(by="operator", note="limit reset")
    place.play(OK_STEPS)
    assert place.run().status == "ok"
    argv = place.started_with()["argv"]
    assert argv[argv.index("--model") + 1] == MODEL and "--fallback-model" not in argv


@pytest.mark.parametrize(
    "changes",
    [
        {"text": "Login expired · Please run /login"},
        {"text": "API Error: 401 Invalid authentication credentials"},
        {"text": "Failed to authenticate: OAuth session expired and could not be refreshed"},
        {"text": "request failed", "api_error_status": 401},
    ],
)
def test_an_expired_login_ends_the_session_and_stops_the_cycle(tmp_path, changes):
    failed = _result(is_error=True, subtype="error_during_execution", **changes)
    place = Place(tmp_path, steps=[{"event": INIT}, {"event": failed}], exit=1)

    result = place.run()

    assert result.status == "auth_failed"
    assert place.ledger.blocked == (f"stopped:auth_failed:{result.ledger_session}",)


def test_a_login_that_expires_before_the_client_says_anything_is_found_in_its_log(tmp_path):
    place = Place(tmp_path, steps=[{"stderr": "Login expired · Please run /login"}], exit=1)

    result = place.run()

    assert result.status == "auth_failed" and result.init is None
    assert "Login expired" in (result.stream_path.parent / "client.log").read_text()


@pytest.mark.parametrize(
    ("steps", "exit_code", "status"),
    [
        ([{"event": INIT}, {"event": _result(is_error=True, subtype="error_max_turns")}], 1, "error"),
        ([{"event": INIT}, {"event": _result(subtype="error_during_execution")}], 0, "error"),
        ([{"event": INIT}, {"event": _result()}], 3, "error"),  # a result that says success and an exit that does not
        ([{"event": INIT}, {"event": _assistant("m1")}], 1, "error"),  # ended without a result
        ([], 1, "failed_to_start"),
        ([{"raw": "not json at all"}, {"raw": "[1, 2]"}], 2, "failed_to_start"),
    ],
)
def test_other_endings_are_told_as_they_are(tmp_path, steps, exit_code, status):
    place = Place(tmp_path, steps=steps, exit=exit_code)

    result = place.run()

    assert result.status == status
    assert not any(reason.startswith("stopped:") for reason in place.ledger.blocked)


def test_lines_that_are_not_events_are_counted_and_do_not_end_the_session(tmp_path):
    place = Place(tmp_path, steps=[{"raw": "warning: something"}, {"event": INIT}, {"raw": ""}, {"event": _result()}])

    result = place.run()

    assert result.status == "ok"
    assert place.ends()[0]["raw"]["unreadable_lines"] == 1


# -------------------------------------------------------------- what is not started at all
def test_a_configuration_directory_that_is_not_logged_in_starts_nothing(tmp_path):
    place = Place(tmp_path, login={"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"})

    with pytest.raises(RoleRefused) as refused:
        place.run()

    assert refused.value.reasons == ("not_logged_in",)
    assert len(place.ledger.entries) == 1 and not (place.config / "last-session.json").exists()


@pytest.mark.parametrize(
    ("login", "reason"),
    [
        ({"loggedIn": True, "authMethod": "api_key", "apiProvider": "firstParty"}, "login_is_not_the_subscription:api_key"),
        ({"loggedIn": True, "authMethod": "oauth_token", "apiProvider": "firstParty"}, "login_is_not_the_subscription:oauth_token"),
        ({"loggedIn": True, "authMethod": "third_party", "apiProvider": "bedrock"}, "login_is_not_the_subscription:third_party"),
        ({"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "vertex"}, "login_is_not_the_subscription:claude.ai"),
    ],
)
def test_a_login_by_another_route_than_the_subscription_starts_nothing(tmp_path, login, reason):
    place = Place(tmp_path, login=login)

    with pytest.raises(RoleRefused) as refused:
        place.run()

    assert refused.value.reasons == (reason,)
    assert len(place.ledger.entries) == 1


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"role": "planner"}, "not_a_role_of_the_campaign:planner"),
        ({"tools": ("Read", "Bash")}, "only_file_tools_are_given_to_a_role"),
        ({"tools": ("Read", "WebFetch")}, "only_file_tools_are_given_to_a_role"),
        ({"tools": ()}, "only_file_tools_are_given_to_a_role"),
        ({"prompt": "  "}, "a_session_needs_a_prompt_and_a_system_prompt"),
        ({"system_prompt": ""}, "a_session_needs_a_prompt_and_a_system_prompt"),
        ({"wall_clock_s": 0}, "a_session_needs_a_wall_clock"),
        ({"wall_clock_s": None}, "a_session_needs_a_wall_clock"),
    ],
)
def test_a_request_that_is_not_one_of_the_campaign_starts_nothing(tmp_path, changes, reason):
    place = Place(tmp_path)

    with pytest.raises(RoleRefused) as refused:
        place.run(**changes)

    assert refused.value.reasons == (reason,)
    assert len(place.ledger.entries) == 1 and not (place.config / "last-session.json").exists()


def test_a_workspace_has_to_be_a_directory_of_its_own(tmp_path):
    place = Place(tmp_path)
    link = tmp_path / "link"
    link.symlink_to(REPOSITORY)

    for workspace in (tmp_path / "missing", link):
        with pytest.raises(RoleRefused) as refused:
            place.run(workspace=workspace)
        assert refused.value.reasons == ("workspace_is_not_a_directory",)


def test_every_role_of_the_campaign_can_be_started_and_draws_on_the_same_ledger(tmp_path):
    place = Place(tmp_path)

    for role in ("actor", "coordinator", "verifier", "final_report", "skill_reviewer"):
        assert place.run(role=role).status == "ok"

    assert place.ledger.spent_tokens == 5 * 300
    assert [entry["role"] for entry in place.ledger.entries if entry["entry"] == "session_start"] == [
        "actor",
        "coordinator",
        "verifier",
        "final_report",
        "skill_reviewer",
    ]


def test_a_session_the_ledger_refuses_is_not_started(tmp_path):
    place = Place(tmp_path)

    with pytest.raises(RoleRefused) as refused:
        place.run(estimate_tokens=ALLOWANCE + 1)

    assert refused.value.reasons == ("ledger:estimate_beyond_what_is_left",)
    assert not (place.config / "last-session.json").exists()


def test_a_session_of_a_registered_diagnostic_is_charged_to_the_reserve(tmp_path):
    # Framework 0.32.0 (PROJECT.md D73, decision 4): a request names the registered conditional diagnostic it belongs to;
    # the ledger refuses one that is not registered, and charges the session to the reserve, not to the formal plan.
    place = Place(tmp_path)

    with pytest.raises(RoleRefused) as refused:
        place.run(diagnostic="ablation")
    place.ledger.register_diagnostic(
        "ablation", trigger="a change qualifies", question="what it contributes downstream", allowance_tokens=100_000,
        by="operator", note="registered before the learning cycles",
    )
    place.ledger.record_diagnostic_trigger("ablation", evidence="the host's record of the locked target", by="operator")
    result = place.run(diagnostic="ablation")
    formal = place.run()

    assert refused.value.reasons == ("ledger:diagnostic_not_registered:ablation",)
    assert not (place.root / "refused").exists() and result.status == "ok" and formal.status == "ok"
    assert (place.ledger.diagnostic_spent_tokens, place.ledger.formal_spent_tokens) == (300, 300)
    assert [entry.get("diagnostic") for entry in place.ledger.entries if entry["entry"] == "session_start"] == ["ablation", None]


def test_a_configuration_that_is_not_the_approved_one_starts_nothing(tmp_path):
    place = Place(tmp_path)
    changed = copy.deepcopy(CAMPAIGN)
    changed["experiment"]["effort"] = "low"

    with pytest.raises(ValueError, match="experiment.effort"):
        place.run(campaign=changed)

    assert len(place.ledger.entries) == 1 and not (place.config / "last-session.json").exists()


def test_the_version_and_the_login_are_asked_of_the_client_inside_the_sandbox(tmp_path):
    place = Place(tmp_path, version="2.1.323 (Claude Code)")

    assert client_version(place.home, place.workspace) == "2.1.323 (Claude Code)"
    assert login_status(place.home, place.workspace) == {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"}


# ------------------------------------------------------------------------ the stream alone
def test_the_stream_counts_one_usage_for_each_message():
    stream = SessionStream()
    for event in (INIT, _assistant("m1"), _assistant("m1"), _assistant("m2", inp=1, created=1, out=1, read=1)):
        stream.feed(json.dumps(event))

    assert stream.stream_usage == _usage(inp=101, created=21, out=31, read=1001)
    assert stream.stream_budget_tokens == 153
    assert stream.final_usage() == (stream.stream_usage, False)


def _thinking(delta) -> str:
    return json.dumps({"type": "system", "subtype": "thinking_tokens", "estimated_tokens": 0, "estimated_tokens_delta": delta})


def test_the_output_of_the_stream_is_estimated_from_the_thinking_it_announces_and_the_text_it_shows():
    """An event of the stream carries the output count of the start of its message (64 of 41,998
    tokens for the actor of the rehearsal of 2026-11-13)."""
    stream = SessionStream()
    stream.feed(json.dumps(INIT))
    for delta in (50, 100, -7, True, "40", None):  # only a positive whole number is an announcement
        stream.feed(_thinking(delta))
    content = [{"type": "text", "text": "x" * 10}, {"type": "tool_use", "name": "Write", "input": {"a": "bb"}}, "odd"]
    stream.feed(json.dumps({"type": "assistant", "message": {"id": "m1", "usage": _usage(out=8), "content": content}}))

    # 150 announced; 10 characters of text and the 11 of '{"a": "bb"}': 21 characters, 7 tokens.
    assert stream.output_estimate == 157
    assert stream.stream_usage == _usage(out=157)
    assert stream.stream_budget_tokens == 100 + 20 + 157
    assert stream.final_usage() == (_usage(out=157), False)


def test_the_count_of_the_stream_is_kept_where_it_is_the_larger_one():
    stream = SessionStream()
    stream.feed(_thinking(10))
    stream.feed(json.dumps(_assistant("m1", out=30)))

    assert stream.output_estimate == 10 and stream.stream_usage == _usage(out=30)


def test_the_usage_a_session_returns_is_charged_and_not_the_estimate(tmp_path):
    place = Place(tmp_path, steps=[OK_STEPS[0], {"raw": _thinking(5_000)}, *OK_STEPS[1:]])

    result = place.run()

    assert result.reconciled is True and result.usage == _usage(inp=200, created=40, out=60, read=2000)
    raw = place.ends()[0]["raw"]
    assert raw["output_estimate"] == 5_000 and raw["stream_usage"]["output_tokens"] == 5_000


def test_a_session_that_is_stopped_is_charged_what_the_stream_let_be_estimated(tmp_path):
    steps = [{"event": INIT}, {"event": _assistant("m1")}, {"raw": _thinking(5_000)}, {"sleep": 60}, {"event": _result()}]
    place = Place(tmp_path, steps=steps)

    result = place.run(wall_clock_s=1.5)

    assert result.status == "timeout" and result.reconciled is False
    assert result.usage == _usage(out=5_000) and place.ledger.spent_tokens == 100 + 20 + 5_000


def test_a_message_without_a_usage_makes_the_sum_of_the_stream_unknown():
    stream = SessionStream()
    stream.feed(json.dumps(_assistant("m1")))
    stream.feed(json.dumps({"type": "assistant", "message": {"id": "m2", "content": []}}))

    assert stream.stream_usage is None and stream.stream_budget_tokens == 0


def test_classification_reads_the_result_the_exit_and_the_log():
    stream = SessionStream()
    stream.feed(json.dumps(INIT))
    assert classify(stream, stopped=None, exit_code=1, log_text="") == "error"
    assert classify(stream, stopped="timeout", exit_code=None, log_text="Login expired") == "timeout"
    assert classify(SessionStream(), stopped=None, exit_code=1, log_text="You've hit your weekly limit") == "limit_reached"
    stream.feed(json.dumps(_result()))
    assert classify(stream, stopped=None, exit_code=0, log_text="") == "ok"
