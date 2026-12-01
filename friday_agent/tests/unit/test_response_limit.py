"""What the launcher sees when a response reaches the client's output limit (framework 0.33.0): logged, warned of, never a stop.

The user's instruction of 2026-11-29 (PROJECT.md D82): "Use only signals observable to the launcher at the time. A hit,
elapsed time, or lack of a file write alone is insufficient grounds to stop. A saved portion of a deliverable or a new
tool result can show progress. Treat missing telemetry as unknown. Consider a stop only at a retry boundary ... If the
evidence is insufficient, log and warn under the existing allowance."

The streams of these tests are made up, in the form the client writes them.
"""

from __future__ import annotations

import json

from friday_agent import roles
from friday_agent.roles import SessionStream, limit_observations

HIT = {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": "Output token limit hit. Resume directly."}]}}
THINKING = {"type": "system", "subtype": "thinking_tokens", "estimated_tokens_delta": 50}
READ = {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "a file"}]}}


def call(name, path, content="x"):
    return {"type": "assistant", "message": {"id": "m", "model": "<model>", "content": [{"type": "tool_use", "name": name, "input": {"file_path": path, "content": content}}]}}


def fed(*events):
    stream = SessionStream()
    for event in events:
        stream.feed(json.dumps(event))
    return stream


def test_a_retry_boundary_is_the_clients_own_message_and_closes_a_stretch():
    stream = fed(call("Read", "/work/task.md"), READ, THINKING, HIT, THINKING, THINKING, HIT, call("Write", "/work/out/program.py"), READ)
    assert stream.limit_hits == 2 and len(stream.stretches) == 2
    assert stream.stretches[0] == {"events": 3, "tool_results": 1, "saves": 0, "text_characters": 0, "thinking_tokens_announced": 50}
    assert stream.stretches[1] == {"events": 2, "tool_results": 0, "saves": 0, "text_characters": 0, "thinking_tokens_announced": 100}
    # a message of the user that is no boundary, and a file saved elsewhere than the hand-over directory, are not counted as one
    assert fed({"type": "user", "message": {"content": [{"type": "text", "text": "Read /work/task.md first."}]}}, call("Write", "/work/notes.txt")).stretches == []


def test_progress_is_a_tool_result_or_a_saved_part_of_the_hand_over_and_missing_telemetry_is_unknown():
    reading, thinking, nothing = {"events": 9, "tool_results": 4}, {"events": 30, "thinking_tokens_announced": 127_000}, {"events": 0}
    saving = {"events": 3, "saves": 1}
    told = limit_observations([reading, thinking, thinking, nothing, thinking, saving, thinking])
    assert [item["progress"] for item in told] == ["seen", "none_seen", "none_seen", "unknown", "none_seen", "seen", "none_seen"]
    assert [item["without_progress_in_a_row"] for item in told] == [0, 1, 2, 0, 1, 0, 1]
    # what the launcher finds in the hand-over directory counts where the stream shows no call that saved it
    assert limit_observations([thinking, thinking], [True, False])[0]["progress"] == "seen" and limit_observations([thinking, thinking], [True, False])[1]["progress"] == "none_seen"
    assert limit_observations([nothing], [False])[0]["progress"] == "unknown"


def test_the_launcher_logs_and_warns_at_a_boundary_and_stops_nothing(tmp_path, capsys):
    workspace = tmp_path / "workspace"
    (workspace / "out").mkdir(parents=True)
    stream, boundaries = SessionStream(), []
    observe = roles._limit_observer(stream, workspace, tmp_path / roles.RESPONSE_LIMIT_FILE, boundaries)
    for event in (READ, THINKING, HIT):
        stream.feed(json.dumps(event))
    observe()
    for event in (THINKING, HIT):
        stream.feed(json.dumps(event))
    observe()
    (workspace / "out" / "program.py").write_text("# a part of the hand-over\n", encoding="utf-8")
    for event in (THINKING, HIT):
        stream.feed(json.dumps(event))
    observe()
    assert [item["progress"] for item in boundaries] == ["seen", "none_seen", "seen"] and boundaries[2]["out_changed"] is True
    assert boundaries[1]["warning"] and boundaries[0]["warning"] is None
    lines = [json.loads(line) for line in (tmp_path / roles.RESPONSE_LIMIT_FILE).read_text(encoding="utf-8").splitlines()]
    assert [line["boundary"] for line in lines] == [1, 2, 3]
    assert "the session goes on under its allowance" in capsys.readouterr().err
