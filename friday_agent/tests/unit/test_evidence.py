"""Compact evidence: one episode in a small dictionary, made from its public record only."""

from __future__ import annotations

import json

import pytest

from friday_agent import skill_model
from friday_agent.broker import ProcessLimits
from friday_agent.evidence import INDEX_FILE, SOURCE, evidence_digest, write_digests
from friday_agent.isolation.planner import Bounds
from friday_agent.libero_episode import HOST_ONLY_KEYS
from friday_agent.recording import PUBLIC_RECORD, DiskPublicRecorder
from friday_agent.rows import read_rows
from friday_agent.run import run_episode
from friday_agent.trajectory import export_trajectory
from support import Rig
import test_replay
import test_trajectory

# The example of the guide with an account of its own at the end: nothing of a real task.
ACCOUNT = skill_model.EXAMPLE_PROGRAM + """

def conclude(facts, history, end):
    return {"task": "complete" if end["goal_observed"] else "incomplete",
            "requirements": [{"name": "nothing else turned", "status": "held", "evidence": "the other joints read as at the start"}],
            "revision_request": {"what": "the scope of `raised`", "why": "never tried from another angle", "evidence": ["step 1"]},
            "evidence": "skills run: " + ", ".join(entry["skill"] for entry in history)}
"""


def _planned_episode(tmp_path, name: str = "episode", *, account: bool = True):
    """The public record, on disk, of one episode of the example skill model in the program worker."""
    (tmp_path / name).mkdir(parents=True)
    recorder = DiskPublicRecorder(tmp_path / "public" / name)
    rig = Rig(tmp_path / name, recorder=recorder)
    declaration = {**skill_model.example_model(), **({"conclude": "conclude"} if account else {})}
    composed = skill_model.compose(ACCOUNT, json.dumps(declaration), ordering="guided", bounds=Bounds())
    report = run_episode(
        adapter=rig.adapter,
        task_ref=rig.task_ref,
        seed=1,
        program_source=composed,
        process_limits=ProcessLimits(program_s=60.0, monitor_callback_s=30.0),
        planner=True,
    )
    recorder.close()
    assert report.valid, report.invalid_reasons
    return recorder.directory


def _keys(value) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {key for item in value.values() for key in _keys(item)}
    if isinstance(value, list):
        return {key for item in value for key in _keys(item)}
    return set()


def test_a_digest_tells_what_the_planner_chose_did_and_judged_step_by_step(tmp_path):
    public = _planned_episode(tmp_path)

    digest = evidence_digest(public)

    assert digest["source"] == SOURCE == "public record only" and digest["ordering"] == "guided"
    assert digest["plans"] == [["raise_arm", "press"], ["press"]]
    assert [(step["index"], step["skill"], step["execution"]["status"], step["judgement"]) for step in digest["steps"]] == [
        (0, "raise_arm", "done", "as_predicted"),
        (1, "press", "done", "as_predicted"),
    ]
    first = digest["steps"][0]
    assert first["effects"] == {"angle": "confirmed"} and first["deviations"] == [] and first["execution"]["reason"] is None
    assert isinstance(first["key"], str) and isinstance(first["at_step"], int)  # the control step its row was written at
    assert digest["revisions"] == []
    end = digest["planner_end"]
    assert end["goal_observed"] is True and end["why"] == "the goal is observed" and end["counters"]["execution_attempts"] == 2
    steps = sum(1 for row in read_rows(public, PUBLIC_RECORD) if row["record"] == "step")
    assert digest["end"] == {"termination_reason": "program_end", "declaration": "unknown", "control_steps": steps, "program_ending": "result"}
    assert isinstance(digest["bundle_hash"], str) and len(digest["bundle_hash"]) == 64


def test_the_models_own_account_is_part_of_the_digest_only_when_it_gave_one(tmp_path):
    with_account = evidence_digest(_planned_episode(tmp_path, "with"))
    without = evidence_digest(_planned_episode(tmp_path, "without", account=False))

    assert with_account["account"] == {
        "task": "complete",
        "requirements": [{"name": "nothing else turned", "status": "held", "evidence": "the other joints read as at the start"}],
        "revision_request": {"what": "the scope of `raised`", "why": "never tried from another angle", "evidence": ["step 1"]},
        "evidence": "skills run: raise_arm, press",
        "error": None,
    }
    assert "account" not in without and {key: value for key, value in with_account.items() if key not in ("account", "bundle_hash")} == {
        key: value for key, value in without.items() if key != "bundle_hash"
    }


def test_a_digest_of_an_export_is_the_digest_of_its_record(tmp_path):
    public = _planned_episode(tmp_path)
    out = tmp_path / "export"
    export_trajectory(public, out, program_source=ACCOUNT, frame_stride=20)

    assert evidence_digest(out) == evidence_digest(public)
    assert "the model's own account | task complete" in (out / "digest.md").read_text()  # and the export's own digest names it
    with pytest.raises(ValueError, match="neither the public record of an episode nor an export"):
        evidence_digest(tmp_path)


def test_a_digest_tells_what_a_monitor_raised_and_asked_for_and_an_episode_of_a_fixed_program_has_no_plans(tmp_path):
    judged = evidence_digest(test_replay.write_record(tmp_path / "judged", judged=True, bundle="a" * 64))
    fixed = evidence_digest(test_trajectory.write_record(tmp_path / "fixed"))

    assert judged["monitor"]["checks"] == 2 and judged["monitor"]["events"] == {"slow": {"checks": 1, "first_step": 20, "last_step": 20}}
    assert judged["monitor"]["requests"] == [{"request": "declare_done", "step": 40, "monitor": "watch"}]
    assert judged["monitor"]["request_outcomes"] == [{"request": "declare_done", "step": 40, "outcome": "confirmed"}]
    assert judged["plans"] == [] and judged["steps"] == [] and judged["planner_end"] is None and judged["bundle_hash"] == "a" * 64
    assert fixed["monitor"] == {"checks": 0, "events": {}, "requests": [], "request_outcomes": []} and fixed["plans"] == []
    assert fixed["end"]["termination_reason"] == "program_end"


def test_nothing_a_row_holds_besides_the_named_fields_reaches_a_digest(tmp_path):
    """A digest picks named fields. A row that carried something of the host by mistake would not pass it on."""
    public = _planned_episode(tmp_path)
    path = public / f"{PUBLIC_RECORD}.jsonl"
    polluted = []
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if row.get("record") in ("event", "monitor"):
            row.update(task_success=True, reward=1.0, seed=7, sim_state_sha256="f" * 64)
            if isinstance(row.get("planner"), dict):
                row["planner"].update(task_success=True, withheld_observation={"thing_pos": [0.1, 0.2, 0.3]}, bddl_path="/host/scene.bddl")
                for effect in row["planner"].get("effects") or []:
                    effect["sim_state"] = [1, 2, 3]
        polluted.append(json.dumps(row))
    path.write_text("\n".join(polluted) + "\n")

    digest = evidence_digest(public)
    written = write_digests(tmp_path / "digests", {"0001": public})

    assert not (_keys(digest) & HOST_ONLY_KEYS)
    text = json.dumps(digest) + "".join((tmp_path / "digests" / name).read_text() for name in written)
    for word in ("task_success", "withheld_observation", "sim_state", "bddl_path", "/host/scene.bddl", "reward", str(tmp_path)):
        assert word not in text, word


def test_the_digests_of_a_set_of_episodes_are_written_with_an_index_of_one_line_each(tmp_path):
    first = _planned_episode(tmp_path, "one")
    second = _planned_episode(tmp_path, "two")
    monitored = test_replay.write_record(tmp_path / "judged", judged=True, bundle="a" * 64)

    written = write_digests(tmp_path / "evidence", {"0009": first, "0010": second, "0011": monitored})

    assert written == ["0009.json", "0010.json", "0011.json", INDEX_FILE]
    assert json.loads((tmp_path / "evidence" / "0009.json").read_text()) == evidence_digest(first)
    index = (tmp_path / "evidence" / INDEX_FILE).read_text()
    rows = [line for line in index.splitlines() if line.startswith("| `00")]
    assert [row.split("|")[1].strip() for row in rows] == ["`0009`", "`0010`", "`0011`"]
    assert [row.split("|")[2].strip() for row in rows] == ["A", "A", "B"]  # the two runs of one bundle share a letter
    assert "raise_arm -> press; press" in rows[0] and "raise_arm as_predicted, press as_predicted" in rows[0]
    assert "the goal is observed" in rows[0] and "task complete; asks for a revision" in rows[0]
    assert "`slow`: 1, 20 to 20" in rows[2] and "declare_done at 40" in rows[2]
    assert "does not say whether a task succeeded or whether an event was right" in " ".join(index.split())
    with pytest.raises(ValueError, match="named by letters"):
        write_digests(tmp_path / "other", {"../outside": first})


def test_the_executions_of_a_named_skill_are_listed_one_line_each_with_their_bindings(tmp_path):
    """Framework 0.18.0 (the user's instruction of 2026-11-19, PROJECT.md D59, item 3: "Experience should generalize
    through relevant scene and action properties where supported"). What a model learns of a skill across episodes
    needs the binding of every execution beside its outcome; the digests of the episodes hold the outcome only.
    The table restates rows of the planner's trace and nothing else."""
    first = _planned_episode(tmp_path, "one")
    second = _planned_episode(tmp_path, "two")

    written = write_digests(tmp_path / "evidence", {"0009": first, "0010": second}, executed=("raise_arm",))

    assert written == ["0009.json", "0010.json", INDEX_FILE, "executed-raise_arm.csv"]
    lines = (tmp_path / "evidence" / "executed-raise_arm.csv").read_text().splitlines()
    comment = [line for line in lines if line.startswith("#")]
    header, rows = [line for line in lines if not line.startswith("#")][0].split(","), [line.split(",") for line in lines if not line.startswith("#")][1:]
    assert "restates rows of the planner's trace" in " ".join(comment) and "not a judgement of the host" in " ".join(comment)
    assert header[:5] == ["episode", "bundle", "started_at_step", "ended_at_step", "control_steps"]
    assert header[5:] == ["by", "execution", "reason", "judgement", "completion", "deviations", "angle", "angle_difference"]
    assert [row[0] for row in rows] == ["0009", "0010"] and {row[1] for row in rows} == {"A"}
    for row in rows:
        told = dict(zip(header, row, strict=True))
        assert told["by"] == "0.05" and told["execution"] == "done" and told["judgement"] == "as_predicted" and told["deviations"] == "0"
        assert told["angle"] == "confirmed" and 0.0 <= float(told["angle_difference"]) <= 0.02
        assert int(told["ended_at_step"]) - int(told["started_at_step"]) == int(told["control_steps"]) > 0
    # Without the option nothing more is written than before, and a skill that never ran gives a table without rows.
    assert write_digests(tmp_path / "plain", {"0009": first}) == ["0009.json", INDEX_FILE]
    write_digests(tmp_path / "none", {"0009": first}, executed=("no_such_skill",))
    assert [line for line in (tmp_path / "none" / "executed-no_such_skill.csv").read_text().splitlines() if not line.startswith("#")][1:] == []
    with pytest.raises(ValueError, match="named by"):
        write_digests(tmp_path / "bad", {"0009": first}, executed=("../x",))


def test_nothing_a_row_holds_besides_the_named_fields_reaches_the_table_of_executions(tmp_path):
    public = _planned_episode(tmp_path)
    path = public / f"{PUBLIC_RECORD}.jsonl"
    polluted = []
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if isinstance(row.get("planner"), dict):
            row["planner"].update(task_success=True, withheld_observation={"thing_pos": [0.1, 0.2, 0.3]}, bddl_path="/host/scene.bddl", seed=7)
            for effect in row["planner"].get("effects") or []:
                effect["sim_state"] = [1, 2, 3]
        polluted.append(json.dumps(row))
    path.write_text("\n".join(polluted) + "\n")

    write_digests(tmp_path / "digests", {"0001": public}, executed=("raise_arm", "press"))

    text = "".join(file.read_text() for file in (tmp_path / "digests").glob("executed-*.csv"))
    for word in ("task_success", "withheld_observation", "sim_state", "bddl_path", "/host/scene.bddl", "seed", str(tmp_path)):
        assert word not in text, word



# ------------------------------------------------------------------ validated motion in a digest (framework 0.19.0)
VALIDATING = skill_model.EXAMPLE_PROGRAM + """

def press_validate(facts, binding):
    return {"status": "validated", "evidence": "nothing is in the way of a joint", "motions": [{"leg": "press", "status": "validated", "waypoints": 3}]}
"""


def _validated_episode(tmp_path, name: str = "validated"):
    from friday_agent.isolation.planner import SearchPolicy

    (tmp_path / name).mkdir(parents=True)
    recorder = DiskPublicRecorder(tmp_path / "public" / name)
    rig = Rig(tmp_path / name, recorder=recorder)
    declaration = skill_model.example_model()
    declaration["skills"][0]["validate"] = "press_validate"
    composed = skill_model.compose(VALIDATING, json.dumps(declaration), ordering="guided", bounds=Bounds(), policy=SearchPolicy(version=2, max_validations=4))
    report = run_episode(adapter=rig.adapter, task_ref=rig.task_ref, seed=1, program_source=composed, process_limits=ProcessLimits(program_s=60.0, monitor_callback_s=30.0), planner=True)
    # Two rows as an episode with the checking planner writes them (the stand-in arm has no such planner).
    rig.adapter.record_event("motion_plan", {"status": "refused", "kind": "goal_scene_collision", "ok": False, "carried": 1, "absent": 1, "hold_orientation": True, "goal": "pose", "start": "given"})
    rig.adapter.record_event("motion_execution", {"trajectory_sha256": "a" * 64, "issued": True, "planner": "curobo_v2_pose", "collision_aware": True, "waypoints": 52, "within": None, "outcome": "cancelled", "steps": 20, "waypoints_not_sent": 32})
    recorder.close()
    assert report.valid, report.invalid_reasons
    return recorder.directory


def test_a_digest_tells_what_was_validated_planned_and_sent_and_a_digest_without_such_rows_is_what_it_was(tmp_path):
    """Framework 0.19.0 (the user's instruction of 2026-11-19, about 23:50 CST, PROJECT.md D60: "Give the actor public
    candidate, planning and execution records"; "structured feedback"). The entries restate public rows, field by
    field; an episode without them has no such part, so that the digests of the earlier rounds are what they were."""
    digest = evidence_digest(_validated_episode(tmp_path))

    motion = digest["motion"]
    assert [(item["skill"], item["status"], item["evidence"], item["reused"]) for item in motion["validations"]] == [("press", "validated", "nothing is in the way of a joint", False)] * len(motion["validations"])
    assert motion["validations"] and motion["validations"][0]["motions"] == [{"leg": "press", "status": "validated", "waypoints": 3}]
    assert isinstance(motion["validations"][0]["search"], int) and isinstance(motion["validations"][0]["at_step"], int)
    assert motion["plans"] == [{"at_step": motion["plans"][0]["at_step"], "status": "refused", "kind": "goal_scene_collision", "carried": 1, "absent": 1, "hold_orientation": True, "start": "given", "waypoints": None, "planned_waypoints": None, "duration_s": None, "max_orientation_deviation_deg": None}]
    assert motion["executions"] == [{"at_step": motion["executions"][0]["at_step"], "issued": True, "collision_aware": True, "planner": "curobo_v2_pose", "within": None, "outcome": "cancelled", "steps": 20, "waypoints": 52, "waypoints_not_sent": 32}]
    # Framework 0.21.2: every action of the episode is restated too, with the control steps on checked paths and off them.
    assert motion["counts"] == {
        "validations": {"validated": len(motion["validations"])}, "plans": {"refused": 1}, "executions": {"cancelled": 1}, "unchecked_executions": 0,
        "actions": {"completed": len(motion["actions"])}, "control_steps_on_checked_paths": 0, "control_steps_not_on_checked_paths": sum(item["steps"] for item in motion["actions"]),
        # Framework 0.34.0: how the joint paths of the actions were followed, beside whether they were checked.
        "tracking": {"followed": len(motion["actions"])}, "control_steps_the_arm_was_waited_for": 0,
    }
    assert motion["actions"] and motion["actions_omitted"] == 0
    assert all(set(item) == {"at_step", "action", "steps", "outcome", "checked_path", "tracking", "tracking_waited_steps"} and item["checked_path"] is False and item["tracking"] == "followed" for item in motion["actions"])
    # An episode that asked the checking planner nothing has, since 0.21.2, the rows of its actions and nothing else in the part;
    # a record that holds no such rows at all (every record made before 0.21.2) has no such part: its digest is what it was.
    plain = _planned_episode(tmp_path, "plain")
    only_actions = evidence_digest(plain)["motion"]
    assert (only_actions["validations"], only_actions["plans"], only_actions["executions"]) == ([], [], []) and only_actions["actions"]
    record = plain / "record.jsonl"
    record.write_text("".join(line for line in record.read_text(encoding="utf-8").splitlines(keepends=True) if '"action_execution"' not in line), encoding="utf-8")
    assert "motion" not in evidence_digest(plain)
    # The same from an export of the episode.
    exported = tmp_path / "export"
    export_trajectory(tmp_path / "public" / "validated", exported)
    assert evidence_digest(exported)["motion"] == motion
