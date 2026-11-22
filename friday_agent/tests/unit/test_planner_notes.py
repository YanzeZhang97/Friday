"""The host can listen to the notes of the planner of an episode (framework 0.20.0).

A registered fault of an interface (:mod:`friday_agent.interface_fault`) is told which skill is being executed and
when it has ended. The notes are those the public record already keeps as events ``skill_search``: listening
changes nothing of the record, and what a listener raises does not end the episode.
"""

from __future__ import annotations

import json

from friday_agent import skill_model
from friday_agent.broker import ProcessLimits
from friday_agent.isolation.planner import Bounds
from friday_agent.recording import DiskPublicRecorder
from friday_agent.run import PLANNER_EVENT, run_episode
from support import Rig


def _run(tmp_path, name, **options):
    (tmp_path / name).mkdir(parents=True)
    recorder = DiskPublicRecorder(tmp_path / "public" / name)
    rig = Rig(tmp_path / name, recorder=recorder)
    composed = skill_model.compose(skill_model.EXAMPLE_PROGRAM, json.dumps(skill_model.example_model()), ordering="guided", bounds=Bounds())
    report = run_episode(
        adapter=rig.adapter, task_ref=rig.task_ref, seed=1, program_source=composed,
        process_limits=ProcessLimits(program_s=60.0, monitor_callback_s=30.0), planner=True, **options,
    )
    recorder.close()
    rows = [json.loads(line) for line in (recorder.directory / "record.jsonl").read_text(encoding="utf-8").splitlines()]
    return report, [row["planner"] for row in rows if row.get("event") == PLANNER_EVENT]


def test_a_listener_is_told_every_note_of_the_planner_in_order_and_the_record_keeps_the_same_rows(tmp_path):
    heard: list[dict] = []

    report, recorded = _run(tmp_path, "heard", on_planner_note=heard.append)

    assert report.valid, report.invalid_reasons
    kinds = [row["kind"] for row in heard]
    assert kinds[0] == "start" and kinds[-1] in ("end", "conclusion") and "step_start" in kinds and "step" in kinds
    starts = [row["index"] for row in heard if row["kind"] == "step_start"]
    ends = [row["index"] for row in heard if row["kind"] == "step"]
    assert starts == ends and all(kinds.index("step_start") < position for position, kind in enumerate(kinds) if kind == "step")
    assert [row["kind"] for row in recorded] == kinds


def test_a_listener_that_raises_does_not_end_the_episode_and_without_one_nothing_changes(tmp_path):
    def broken(row):
        raise RuntimeError("the host's own listener failed")

    report, recorded = _run(tmp_path, "broken", on_planner_note=broken)
    plain_report, plain_recorded = _run(tmp_path, "plain")

    assert report.valid and plain_report.valid
    assert [row["kind"] for row in recorded] == [row["kind"] for row in plain_recorded]


# --------------------------------------------------------------- a listener that fails is the host's to see (0.20.1)
# The user's instruction of 2026-11-21, 20:23 CST (PROJECT.md D62, item 2): "If the host listener that stages a test
# fails, make that failure visible to the evaluator." The episode goes on as before; what failed is kept for the host.
def _run_rig(tmp_path, name, **options):
    (tmp_path / name).mkdir(parents=True)
    recorder = DiskPublicRecorder(tmp_path / "public" / name)
    rig = Rig(tmp_path / name, recorder=recorder)
    composed = skill_model.compose(skill_model.EXAMPLE_PROGRAM, json.dumps(skill_model.example_model()), ordering="guided", bounds=Bounds())
    report = run_episode(
        adapter=rig.adapter, task_ref=rig.task_ref, seed=1, program_source=composed,
        process_limits=ProcessLimits(program_s=60.0, monitor_callback_s=30.0), planner=True, **options,
    )
    recorder.close()
    text = (recorder.directory / "record.jsonl").read_text(encoding="utf-8")
    rows = [json.loads(line) for line in text.splitlines()]
    return report, [row["planner"] for row in rows if row.get("event") == PLANNER_EVENT], rig, text


def test_a_listener_that_raises_is_told_to_the_host_with_each_note_it_failed_on_and_never_to_the_public_record(tmp_path):
    def staging(row):
        if row["kind"] in ("step_start", "step"):
            raise RuntimeError("the staging failed: nothing was moved")

    report, recorded, rig, public = _run_rig(tmp_path, "failed", on_planner_note=staging)

    assert report.valid, report.invalid_reasons  # the episode is what it was: a listener does not end or void it
    expected = [(row["kind"], row["index"]) for row in recorded if row["kind"] in ("step_start", "step")]
    failed = list(report.listener_failures)
    assert expected and [(item["row"]["kind"], item["row"]["index"]) for item in failed] == expected
    assert all(item["exception_type"] == "RuntimeError" and "staging failed" in item["message"] for item in failed)
    told = [row for row in rig.sink.faults if row.get("kind") == "listener_failed"]
    assert len(told) == len(failed) and all(row["exception_type"] == "RuntimeError" for row in told)
    assert "staging failed" not in public and "listener" not in public


def test_a_listener_that_never_raises_leaves_no_failure_behind(tmp_path):
    report, _, rig, _ = _run_rig(tmp_path, "quiet", on_planner_note=lambda row: None)

    assert report.valid and report.listener_failures == ()
    assert not [row for row in rig.sink.faults if row.get("kind") == "listener_failed"]
