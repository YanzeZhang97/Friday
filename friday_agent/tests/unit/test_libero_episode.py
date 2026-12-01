"""The host's entry for an episode on the real simulator, tried on the stand-in.

What a real simulator and real services do is not tested here: the builders
of the adapter and of the providers are replaced. What is tested is what the
entry itself decides -- when it refuses, what it records, when the
development clock starts, what its check of the two records finds.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import stat
from pathlib import Path

import numpy as np
import pytest
from cap_harness.contracts import IKResult, Segmentation, SegmentationSet

from friday_agent import libero_episode
from friday_agent.adapters.fake import FakeNativeEnv, FakeTaskRegistry
from friday_agent.adapters.libero_gated import GatedLiberoAdapter
from friday_agent.campaign import load_campaign
from friday_agent.ledger import UsageLedger
from friday_agent.libero_episode import (
    PINNED_UPSTREAM,
    EpisodePlan,
    GpuWatch,
    PlanRefused,
    motion_reference_digest,
    plans,
    protocol_check,
    register_motion_reference,
    run_plan,
    upstream_refusals,
)
from friday_agent.rows import RowWriter, read_rows
from support import permissive_umask

CAMPAIGN = load_campaign(Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
PROGRAM = """
state = get_robot_state()
seen = segment_text("agentview", "robot arm")
target = list(state.joint_positions["primary"])
target[0] = target[0] + 0.04
moved = move_to_joints(target)
result = {"moved": moved.ok, "steps": moved.steps_executed, "seen": seen.ok}
"""
EGL = {"MUJOCO_GL": "egl", "MUJOCO_EGL_DEVICE_ID": "0", "CUDA_VISIBLE_DEVICES": "0"}
REFERENCE = {"joint": "a_joint", "sign": -1, "unit": "m", "epsilon_q": 0.002, "window_steps": 20, "source": "test"}
PINNED = {"upstream": {**PINNED_UPSTREAM, "root": "/x", "libero_pro": "x"}}


class Sam3:
    def __init__(self) -> None:
        self.calls = 0

    def segment_text(self, camera, text):
        self.calls += 1
        found = Segmentation(
            mask=np.ones(camera.rgb.shape[:2], dtype=bool),
            label=text,
            score=0.9,
            camera_name="agentview",
            frame=camera.frame,
            box_xyxy=(0.0, 0.0, 1.0, 1.0),
        )
        return SegmentationSet(ok=True, segmentations=(found,), error=None, diagnostics={})


class PyRoki:
    def solve_ik(self, *args, **kwargs):
        return IKResult(ok=False, joint_positions=None, arm="primary", error=None, diagnostics={}, embodiment="libero")


class Stage:
    """A plan, a run root and stand-in builders; counts what was built."""

    def __init__(self, tmp_path, *, purpose="host_preflight", success_from_step=None, budget=60) -> None:
        tmp_path.mkdir(parents=True, exist_ok=True)
        self.root = tmp_path / "run"
        self.program = tmp_path / "program.py"
        self.program.write_text(PROGRAM, encoding="utf-8")
        self.plan = EpisodePlan(
            name="episode",
            purpose=purpose,
            suite="fake_suite",
            task_id=0,
            task_name="fake",
            init_mode="saved",
            seed=1,
            program=self.program,
            program_sha256=hashlib.sha256(PROGRAM.encode()).hexdigest(),
            step_budget=budget,
            wall_clock_s=120.0,
            settle_steps=2,
            native_horizon=budget,
        )
        self.built = 0
        self.envs: list[FakeNativeEnv] = []
        self.sam3 = Sam3()
        self.success_from_step = success_from_step
        self.answering = {"sam3", "pyroki"}

    def build_adapter(self, plan, *, sink, recorder, monitors=()):
        self.built += 1
        registry = FakeTaskRegistry(self.root / "hidden_task_definition.bddl")

        def factory(**options):
            env = FakeNativeEnv(horizon=options["horizon"], success_from_step=self.success_from_step)
            self.envs.append(env)
            return env

        adapter = GatedLiberoAdapter(
            registry=registry,
            env_factory=factory,
            sink=sink,
            limits=plan.limits,
            recorder=recorder,
            monitors=monitors,
            mode="monitored" if monitors else "collection_only",
        )
        return adapter, registry.metadata.task_ref

    def run(self, plan=None, **options):
        options.setdefault("environment", EGL)
        options.setdefault("identity", lambda: PINNED)
        return run_plan(
            plan if plan is not None else self.plan,
            self.root,
            sam3_url="http://sam3",
            pyroki_url="http://pyroki",
            build_adapter=self.build_adapter,
            build_providers=lambda sam3_url, pyroki_url: {"sam3": self.sam3, "pyroki": PyRoki()},
            answers=lambda url: url.split("//")[1] in self.answering,
            watch=lambda: GpuWatch(period_s=60.0, snapshot=lambda: [{"index": 0, "used_mib": 100}]),
            **options,
        )

    def ledger(self):
        return UsageLedger.open(self.root.parent / "ledger.jsonl", campaign=CAMPAIGN)

    def public(self):
        return read_rows(self.root / "public" / "episode", "record")

    def host(self):
        return read_rows(self.root / "host_only" / "episode", "host")


# --------------------------------------------------------------------------------- the plans
def test_the_plans_are_the_runbooks_episodes_with_the_programs_that_are_on_disk():
    listed = plans()

    microwave, drawer, smoke = listed["microwave-preflight"], listed["drawer-collection"], listed["deployment-smoke"]
    assert (microwave.suite, microwave.task_id, microwave.init_mode, microwave.seed) == ("libero_90", 33, "saved", 1)
    assert (microwave.purpose, microwave.step_budget, microwave.wall_clock_s) == ("host_preflight", 2000, 1200.0)
    assert (drawer.suite, drawer.task_id, drawer.init_mode, drawer.seed) == ("libero_goal_swap", 0, "seeded", 1)
    assert (drawer.purpose, drawer.step_budget, drawer.wall_clock_s) == ("development_collection", 2000, 1800.0)
    # The smoke runs on the preflight scene: a reset of the drawer task is a development reset.
    assert (smoke.suite, smoke.task_id, smoke.purpose) == ("libero_90", 33, "deployment_smoke")
    for plan in listed.values():
        assert hashlib.sha256(plan.program.read_bytes()).hexdigest() == plan.program_sha256
        assert (plan.native_horizon, plan.settle_steps, plan.camera_width, plan.camera_height) == (2000, 10, 800, 512)
        assert plan.limits.max_recoveries == 0
    # The simulator's horizon is the runbook's 2,000 steps for every plan, whatever its own budget.
    assert smoke.step_budget < 2000 and smoke.limits.native_horizon == 2000 and smoke.limits.step_budget == smoke.step_budget
    assert microwave.program.name == "close_microwave.py" and drawer.program.name == "open_middle_drawer.py"
    assert "ASPIRE-v1/examples/libero" in str(drawer.program)


@pytest.mark.parametrize(
    "change",
    [{"purpose": "confirmation"}, {"init_mode": "random"}, {"name": "a/b"}, {"name": ".."}, {"program_sha256": "ABC"}, {"seed": -1}, {"task_id": True}],
)
def test_a_plan_that_is_not_well_formed_is_refused_when_it_is_written(tmp_path, change):
    with pytest.raises(ValueError):
        dataclasses.replace(Stage(tmp_path).plan, **change)


# ------------------------------------------------------------------------------- one episode
def test_a_plan_runs_once_and_leaves_both_records_and_the_hosts_summary(tmp_path):
    stage = Stage(tmp_path)

    with permissive_umask():
        summary = stage.run()

    assert summary["valid"] is True and summary["invalid_reasons"] == [] and summary["llm_calls"] == 0
    assert summary["plan"]["name"] == "episode" and summary["rendering"] == EGL
    assert summary["evaluation"]["complete"] is True and summary["evaluation"]["task_success"] is False
    assert summary["protocol"]["steps_agree"] and summary["protocol"]["program_ending"] == "result"
    assert summary["resources"]["public_bytes"] > 0 and summary["resources"]["host_only_bytes"] > 0
    assert summary["gpu"]["before"] == [{"index": 0, "used_mib": 100}]
    program = [row for row in stage.public() if row.get("event") == "program_end"][0]
    assert program["result"]["moved"] is True and program["result"]["seen"] is True
    path = stage.root / "host_only" / "episode" / "summary.json"
    assert json.loads(path.read_text())["bundle_hash"] == summary["bundle_hash"]
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert stage.envs[0].closed  # the entry built the adapter and closes it


def test_the_hosts_summary_is_not_below_the_public_directory(tmp_path):
    stage = Stage(tmp_path)

    stage.run()

    names = {path.name for path in (stage.root / "public").rglob("*")}
    assert "summary.json" not in names and "evaluation.json" not in names
    assert "task_success" not in (stage.root / "public" / "episode" / "record.jsonl").read_text()


def test_every_call_of_a_provider_is_in_the_public_record(tmp_path):
    stage = Stage(tmp_path)

    summary = stage.run()

    calls = [row for row in stage.public() if row.get("event") == "provider_call"]
    assert [(row["provider"], row["method"], row["ok"]) for row in calls] == [("sam3", "segment_text", True)]
    assert calls[0]["request"]["args"][1] == "robot arm" and calls[0]["result"]["$type"] == "SegmentationSet"
    assert stage.sam3.calls == 1
    assert summary["protocol"]["provider_calls"]["sam3.segment_text"]["calls"] == 1
    assert summary["protocol"]["provider_calls"]["sam3.segment_text"]["failed"] == 0


def test_a_provider_call_that_fails_is_counted_as_failed(tmp_path):
    stage = Stage(tmp_path)
    program = PROGRAM + "ik = solve_ik(state.end_effector_poses[\"primary\"])\nresult[\"ik\"] = ik.ok\n"
    stage.program.write_text(program, encoding="utf-8")
    plan = dataclasses.replace(stage.plan, program_sha256=hashlib.sha256(program.encode()).hexdigest())

    calls = stage.run(plan=plan)["protocol"]["provider_calls"]

    assert (calls["pyroki.solve_ik"]["calls"], calls["pyroki.solve_ik"]["failed"]) == (1, 1)
    assert (calls["sam3.segment_text"]["calls"], calls["sam3.segment_text"]["failed"]) == (1, 0)


# ---------------------------------------------------------------------------------- refusals
def _refused(stage, **options) -> PlanRefused:
    with pytest.raises(PlanRefused) as caught:
        stage.run(**options)
    assert stage.built == 0  # nothing was built
    return caught.value


def test_a_run_directory_serves_one_episode(tmp_path):
    stage = Stage(tmp_path)
    stage.run()
    stage.built = 0

    assert _refused(stage).reasons == ("run_directory_was_used",)


def test_a_program_that_is_not_the_one_the_plan_names_is_refused(tmp_path):
    stage = Stage(tmp_path)
    stage.program.write_text(PROGRAM + "\n# changed\n", encoding="utf-8")

    refused = _refused(stage)

    assert refused.reasons == ("program_is_not_the_one_the_plan_names",)
    assert not (stage.root / "public").exists()


def test_a_program_that_cannot_be_read_is_refused(tmp_path):
    stage = Stage(tmp_path)
    stage.program.unlink()

    assert _refused(stage).reasons == ("program_not_readable",)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"head": "0" * 40}, "upstream_head_differs"),
        ({"changed_files": ("src/cap_harness/libero/adapter.py", "src/cap_harness/api.py")}, "upstream_changed_files_differ"),
        ({"changed_files": ()}, "upstream_changed_files_differ"),
        ({"diff_sha256": "0" * 64}, "upstream_diff_differs"),
    ],
)
def test_another_checkout_of_upstream_is_refused(tmp_path, change, reason):
    stage = Stage(tmp_path)
    identity = {"upstream": {**PINNED["upstream"], **change}}

    assert _refused(stage, identity=lambda: identity).reasons == (reason,)
    assert upstream_refusals(PINNED) == []


@pytest.mark.parametrize(
    "environment",
    [{}, {"MUJOCO_GL": "egl"}, {"MUJOCO_GL": "osmesa", "MUJOCO_EGL_DEVICE_ID": "0"}, {"MUJOCO_GL": "egl", "MUJOCO_EGL_DEVICE_ID": "gpu0"}],
)
def test_nothing_is_rendered_on_a_device_the_operator_did_not_name(tmp_path, environment):
    stage = Stage(tmp_path)

    assert _refused(stage, environment=environment).reasons == ("rendering_device_not_chosen",)


def test_a_provider_that_does_not_answer_refuses_the_plan(tmp_path):
    stage = Stage(tmp_path)
    stage.answering = {"sam3"}

    assert _refused(stage).reasons == ("provider_does_not_answer:pyroki",)


def test_every_reason_is_told_at_once(tmp_path):
    stage = Stage(tmp_path)
    stage.answering = set()

    refused = _refused(stage, environment={})

    assert refused.reasons == ("rendering_device_not_chosen", "provider_does_not_answer:sam3", "provider_does_not_answer:pyroki")


# --------------------------------------------------------------- the development collection
def test_a_development_collection_needs_the_ledger_and_the_registered_motion_reference(tmp_path):
    stage = Stage(tmp_path, purpose="development_collection")

    assert _refused(stage).reasons == ("development_needs_the_ledger_of_the_cycle", "motion_reference_not_registered")
    assert _refused(stage, ledger=stage.ledger()).reasons == ("motion_reference_not_registered",)
    assert stage.ledger().development_clock_started_at is None


def test_the_first_development_reset_starts_the_development_clock_once(tmp_path):
    stage = Stage(tmp_path, purpose="development_collection")
    digest = register_motion_reference(stage.root, REFERENCE)
    ledger = stage.ledger()

    summary = stage.run(ledger=ledger)

    started = ledger.development_clock_started_at
    assert started is not None and summary["development_clock_started_at"] == started
    assert summary["motion_reference_sha256"] == digest
    entries = [json.loads(line) for line in (stage.root.parent / "ledger.jsonl").read_text().splitlines()]
    starts = [entry for entry in entries if entry["entry"] == "development_clock_start"]
    assert len(starts) == 1 and starts[0]["reason"] == "first development reset: plan episode"
    # A second collection does not start it again.
    second = dataclasses.replace(stage.plan, name="second")
    again = stage.run(plan=second, ledger=ledger)
    assert again["development_clock_started_at"] == started and ledger.development_clock_started_at == started


def test_the_clock_starts_before_the_reset_and_not_for_a_run_that_is_refused_before_it(tmp_path, monkeypatch):
    stage = Stage(tmp_path, purpose="development_collection")
    register_motion_reference(stage.root, REFERENCE)
    ledger = stage.ledger()
    seen: list = []
    original = stage.build_adapter

    def build(plan, *, sink, recorder):
        adapter, task = original(plan, sink=sink, recorder=recorder)
        reset = adapter.reset
        adapter.reset = lambda task_ref, seed: (seen.append(ledger.development_clock_started_at), reset(task_ref, seed))[1]
        return adapter, task

    stage.build_adapter = build
    stage.run(ledger=ledger)
    assert seen and seen[0] is not None  # started when the reset began

    other = Stage(tmp_path / "other", purpose="development_collection")
    register_motion_reference(other.root, REFERENCE)
    other_ledger = other.ledger()
    monkeypatch.setattr(libero_episode, "run_episode", lambda **options: (_ for _ in ()).throw(libero_episode.RunRefused(("isolation_unavailable",), {})))
    summary = other.run(ledger=other_ledger)
    assert summary["refused"] == ["isolation_unavailable"] and other_ledger.development_clock_started_at is None
    assert "evaluation" not in summary


def test_a_preflight_or_a_smoke_never_starts_the_development_clock(tmp_path):
    for purpose in ("host_preflight", "deployment_smoke"):
        stage = Stage(tmp_path / purpose, purpose=purpose)
        ledger = stage.ledger()

        summary = stage.run(ledger=ledger)

        assert summary["development_clock_started_at"] is None and ledger.development_clock_started_at is None


def test_a_stopped_ledger_refuses_a_development_collection(tmp_path):
    stage = Stage(tmp_path, purpose="development_collection")
    register_motion_reference(stage.root, REFERENCE)
    ledger = stage.ledger()
    session = ledger.start_session(
        role="actor", phase="development", model="claude-opus-5-5", effort="xhigh", estimate_tokens=10, claude_code_version="2.1.323"
    )

    assert _refused(stage, ledger=ledger).reasons == (f"ledger:session_not_ended:{session}",)


# ----------------------------------------------------------------------- the motion reference
def test_the_motion_reference_is_written_once_for_the_owner_and_told_by_its_digest(tmp_path):
    with permissive_umask():
        digest = register_motion_reference(tmp_path, REFERENCE)

    path = tmp_path / "host_only" / "motion_reference.json"
    assert json.loads(path.read_text()) == REFERENCE
    assert digest == hashlib.sha256(path.read_bytes()).hexdigest() == motion_reference_digest(tmp_path)
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600 and stat.S_IMODE(os.stat(path.parent).st_mode) == 0o700
    with pytest.raises(FileExistsError):
        register_motion_reference(tmp_path, {**REFERENCE, "epsilon_q": 0.5})
    assert json.loads(path.read_text()) == REFERENCE
    assert motion_reference_digest(tmp_path / "elsewhere") is None


@pytest.mark.parametrize(
    "change",
    [{"sign": 0}, {"sign": 2}, {"epsilon_q": 0.0}, {"epsilon_q": 1}, {"window_steps": 0}, {"joint": 7}, {"extra": 1}, {"unit": None}],
)
def test_a_motion_reference_that_is_not_complete_is_not_written(tmp_path, change):
    with pytest.raises(ValueError):
        register_motion_reference(tmp_path, {**REFERENCE, **change})
    assert motion_reference_digest(tmp_path) is None


def test_the_summary_tells_the_digest_of_the_motion_reference_and_none_of_its_values(tmp_path):
    stage = Stage(tmp_path, purpose="development_collection")
    register_motion_reference(stage.root, REFERENCE)

    stage.run(ledger=stage.ledger())

    text = (stage.root / "host_only" / "episode" / "summary.json").read_text()
    assert "a_joint" not in text and "epsilon_q" not in text
    assert "a_joint" not in (stage.root / "public" / "episode" / "record.jsonl").read_text()


# ------------------------------------------------------------------- the check of the records
def test_steps_sent_after_the_simulators_success_are_counted(tmp_path):
    stage = Stage(tmp_path, success_from_step=5)

    summary = stage.run()

    check = summary["protocol"]
    # Native step 5 is public step 3 (two settle steps); the move has eight steps.
    assert (check["success_first_native_step"], check["success_first_public_step"]) == (5, 3)
    assert check["action_at_success"] == "move_to_joints" and check["steps_after_success"] == check["public_steps"] - 3 > 0
    assert check["host_only_keys_in_public_record"] == [] and check["terminated_set_in_public_record"] is False
    assert check["steps_agree"] and check["within_step_budget"] and check["episode_end_written"]
    assert summary["evaluation"]["task_success"] is True


def test_an_episode_without_success_has_no_step_of_success(tmp_path):
    check = Stage(tmp_path).run()["protocol"]

    assert check["success_first_native_step"] is None and check["steps_after_success"] is None


def _records(tmp_path, public_rows, host_rows=()):
    public, host = RowWriter(tmp_path / "public", "record"), RowWriter(tmp_path / "host", "host", private=True)
    for record, row in public_rows:
        public.write(record, row)
    for record, row in host_rows:
        host.write(record, row)
    public.close()
    host.close()
    return tmp_path / "host", tmp_path / "public"


@pytest.mark.parametrize("key", ["reward", "done", "sim_state", "task_success", "init_state_index", "withheld_observation"])
def test_a_host_only_key_in_a_public_row_is_found_wherever_it_is(tmp_path, key):
    limits = Stage(tmp_path / "s").plan.limits
    host, public = _records(tmp_path, [("step", {"step_index": 1, "observation": {"deep": [{key: 1}]}})])

    assert protocol_check(host, public, limits=limits)["host_only_keys_in_public_record"] == [key]


def test_a_terminated_flag_in_a_public_row_is_found(tmp_path):
    limits = Stage(tmp_path / "s").plan.limits
    host, public = _records(tmp_path, [("event", {"event": "x", "result": {"terminated": True}})])

    assert protocol_check(host, public, limits=limits)["terminated_set_in_public_record"] is True


def test_the_programs_own_words_are_not_taken_for_a_leak(tmp_path):
    limits = Stage(tmp_path / "s").plan.limits
    host, public = _records(tmp_path, [("event", {"event": "program_end", "result": {"done": True, "seed": 3}, "stdout": "", "ending": "result"})])

    check = protocol_check(host, public, limits=limits)

    assert check["host_only_keys_in_public_record"] == [] and check["program_ending"] == "result"


def test_steps_that_do_not_add_up_are_told(tmp_path):
    limits = Stage(tmp_path / "s").plan.limits  # two settle steps
    host, public = _records(
        tmp_path,
        [("step", {"step_index": 1})],
        [("step", {"step": 1, "done": False}), ("step", {"step": 2, "done": False})],
    )

    check = protocol_check(host, public, limits=limits)

    assert (check["native_steps"], check["public_steps"], check["steps_agree"]) == (2, 1, False)
    assert check["episode_end_written"] is False


# ------------------------------------------------------------------------------- the GPU watch
def test_the_watch_tells_the_memory_before_the_peak_and_their_difference():
    readings = iter([[{"index": 0, "used_mib": 100}, {"index": 1, "used_mib": 50}], [{"index": 0, "used_mib": 400}, {"index": 1, "used_mib": 40}]])

    with GpuWatch(period_s=60.0, snapshot=lambda: next(readings)) as watch:
        pass

    told = watch.describe()
    assert told["peak_used_mib"] == {"0": 400, "1": 40} and told["peak_minus_before_mib"] == {"0": 300, "1": -10}


def test_a_watch_that_cannot_ask_the_driver_tells_nothing_and_does_not_fail():
    with GpuWatch(period_s=60.0, snapshot=lambda: None) as watch:
        pass

    assert watch.describe() == {"before": None, "peak_used_mib": {}, "peak_minus_before_mib": {}, "samples": 0}


# ------------------------------------------------------------------ a revision episode (0.4.0)
MONITOR = """
def monitor(public_observation, action_intent, public_receipt, short_term_state):
    return {
        "goal_status": "not_supported",
        "progress_status": "opening",
        "deviation_events": (),
        "evidence_refs": (),
        "request": "continue",
    }
"""
DRAWER = {**REFERENCE, "joint": "cabinet_drawer_joint", "window_steps": 4}


def _in_the_window(stage):
    """The ledger of a cycle whose clock was amended and whose window an actor session has opened."""
    ledger = stage.ledger()
    ledger.start_development_clock("first development reset: plan drawer-collection")
    ledger.amend_development_clock(by="user", note="test")
    ledger.declare_interfaces_ready(by="Agent A", note="test", interfaces=("trajectory export",), framework_version="0.4.0")
    session = ledger.start_session(
        role="actor", phase="development", model="claude-opus-5-5", effort="xhigh", estimate_tokens=1000, claude_code_version="x"
    )
    usage = {"input_tokens": 1, "cache_creation_input_tokens": 1, "output_tokens": 1, "cache_read_input_tokens": 0}
    ledger.end_session(session, status="ok", usage=usage, reconciled=True, raw={})
    return ledger


def _revision(tmp_path, **changes):
    stage = Stage(tmp_path, purpose="development_revision")
    register_motion_reference(stage.root, DRAWER)
    if changes:
        stage.plan = dataclasses.replace(stage.plan, **changes)
    return stage


def _with_monitor(stage, source=MONITOR):
    from support import valid_spec

    spec_file, source_file = stage.root.parent / "monitor_spec.json", stage.root.parent / "monitor.py"
    spec_file.write_text(json.dumps(valid_spec().to_mapping()))
    source_file.write_text(source)
    stage.plan = dataclasses.replace(
        stage.plan,
        monitor_spec=spec_file,
        monitor_spec_sha256=hashlib.sha256(spec_file.read_bytes()).hexdigest(),
        monitor_source=source_file,
        monitor_source_sha256=hashlib.sha256(source_file.read_bytes()).hexdigest(),
    )
    return stage


def test_a_revision_episode_waits_for_the_development_window(tmp_path):
    stage = _revision(tmp_path)
    ledger = stage.ledger()
    ledger.start_development_clock("first development reset: plan drawer-collection")
    ledger.amend_development_clock(by="user", note="test")

    assert _refused(stage).reasons == ("development_needs_the_ledger_of_the_cycle",)
    assert _refused(stage, ledger=ledger).reasons == ("ledger:development_window_not_started",)
    assert stage.built == 0 and [entry["entry"] for entry in ledger.entries].count("development_reset") == 0


def test_a_revision_episode_in_the_window_is_entered_in_the_ledger_before_its_reset(tmp_path):
    stage = _revision(tmp_path)
    ledger = _in_the_window(stage)

    summary = stage.run(ledger=ledger)

    assert summary["valid"] and summary["development_window_started_at"] == ledger.development_window_started_at
    resets = [entry for entry in ledger.entries if entry["entry"] == "development_reset"]
    assert len(resets) == 1 and resets[0]["reason"] == "plan episode"
    # The original clock start is what it was, and it is not this reset.
    assert summary["development_clock_started_at"] is None
    assert [entry["entry"] for entry in ledger.entries].count("development_clock_start") == 1


def test_a_revision_episode_after_the_window_is_refused(tmp_path):
    stage = _revision(tmp_path)
    ledger = _in_the_window(stage)
    ledger._clock = lambda: ledger.development_window_ends_at + 1.0

    assert _refused(stage, ledger=ledger).reasons == ("ledger:development_window_over",)


def test_a_revision_episode_runs_the_monitor_its_plan_names(tmp_path):
    stage = _with_monitor(_revision(tmp_path))

    summary = stage.run(ledger=_in_the_window(stage))

    assert summary["valid"], summary
    rows = [row for row in stage.public() if row["record"] == "monitor"]
    assert len(rows) == 8 and {row["monitor"] for row in rows} == {"joint_progress"}
    assert stage.public()[0]["mode"] == "monitored"
    assert summary["plan"]["monitor_source_sha256"] == stage.plan.monitor_source_sha256


@pytest.mark.parametrize("which", ["monitor_source", "monitor_spec"])
def test_a_monitor_that_is_not_the_one_the_plan_names_is_refused(tmp_path, which):
    stage = _with_monitor(_revision(tmp_path))
    getattr(stage.plan, which).write_text("changed after the plan was written")

    assert _refused(stage, ledger=_in_the_window(stage)).reasons == ("monitor_is_not_the_one_the_plan_names",)


def test_a_plan_names_a_monitor_by_all_four_of_its_entries_or_by_none(tmp_path):
    stage = _with_monitor(_revision(tmp_path))
    with pytest.raises(ValueError, match="monitor"):
        dataclasses.replace(stage.plan, monitor_spec=None)


def test_a_development_episode_is_measured_against_the_motion_reference_for_the_host_only(tmp_path):
    stage = _with_monitor(_revision(tmp_path))

    summary = stage.run(ledger=_in_the_window(stage))

    motion = summary["motion"]
    # The stand-in's hidden joint moves by -0.002 a step, which this reference calls opening.
    assert motion["control_steps"] == 8 and motion["net_displacement"] == pytest.approx(0.016)
    assert motion["monitors"]["joint_progress"]["over_its_own_window"]["confusion"] == {"opening|opening": 5}
    assert "series" not in motion  # the measurement is in motion.json, beside the host's record
    assert (stage.root / "host_only" / "episode" / "motion.json").is_file()
    assert not list((stage.root / "public").rglob("motion.json"))
    for row in stage.public():
        assert "net_displacement" not in json.dumps(row)


def test_a_reference_that_cannot_be_measured_is_told_to_the_host_and_does_not_undo_the_episode(tmp_path):
    stage = Stage(tmp_path, purpose="development_revision")
    register_motion_reference(stage.root, REFERENCE)  # names a joint the stand-in does not have

    summary = stage.run(ledger=_in_the_window(stage))

    assert summary["valid"] and summary["motion"] == {"error": "ValueError"}


def test_a_preflight_is_not_measured_against_the_motion_reference(tmp_path):
    stage = Stage(tmp_path)
    register_motion_reference(stage.root, DRAWER)

    assert "motion" not in stage.run()


# ------------------------------------------------------- the operator's smoke of the monitor path
def test_the_monitor_smoke_plan_names_the_operators_monitor_on_the_preflight_scene():
    smoke = plans()["monitor-smoke"]

    assert (smoke.suite, smoke.task_id, smoke.purpose, smoke.step_budget) == ("libero_90", 33, "deployment_smoke", 150)
    assert smoke.monitored and smoke.program.name == "deployment_smoke.py"
    assert hashlib.sha256(smoke.monitor_source.read_bytes()).hexdigest() == smoke.monitor_source_sha256
    assert hashlib.sha256(smoke.monitor_spec.read_bytes()).hexdigest() == smoke.monitor_spec_sha256
    spec = libero_episode.spec_from_json(smoke.monitor_spec.read_text())
    assert [entry["name"] for entry in spec.feature_requests()] == ["scene"]
    assert {source["origin"] for source in spec.parameter_sources.values()} == {"human_input"}  # the operator's, not an actor's
    assert "camera.agentview.depth_m" in spec.required_inputs and spec.check_schedule["confirm_hold_steps"] is None


def test_the_operators_smoke_monitor_judges_from_a_frame_and_a_feature_in_its_worker(tmp_path):
    from friday_agent.features import FeatureLimits

    smoke = plans()["monitor-smoke"]
    stage = Stage(tmp_path)
    stage.plan = dataclasses.replace(
        stage.plan,
        monitor_spec=smoke.monitor_spec,
        monitor_spec_sha256=smoke.monitor_spec_sha256,
        monitor_source=smoke.monitor_source,
        monitor_source_sha256=smoke.monitor_source_sha256,
    )

    summary = stage.run(feature_limits=FeatureLimits.of_campaign(CAMPAIGN))

    assert summary["valid"], summary
    (row,) = [row for row in stage.public() if row["record"] == "monitor"]  # eight steps, judged every fifth
    assert row["validity"] == {"valid": True, "reasons": []} and row["request"] == "continue"
    refs = dict(item.split("=") for item in row["evidence_refs"])
    assert refs["check"] == "1" and refs["depth"] == "2x2" and refs["candidates"] == "1" and refs["request"] == "1"
    (asked,) = [row for row in stage.public() if row.get("event") == "feature"]
    assert asked["prompt"] == "microwave" and asked["valid"] is True
    assert stage.sam3.calls == 2  # one for the program, one for the monitor


def test_a_monitored_plan_without_the_limits_of_the_campaign_is_refused_before_any_reset(tmp_path):
    smoke = plans()["monitor-smoke"]
    stage = Stage(tmp_path)
    stage.plan = dataclasses.replace(
        stage.plan,
        monitor_spec=smoke.monitor_spec,
        monitor_spec_sha256=smoke.monitor_spec_sha256,
        monitor_source=smoke.monitor_source,
        monitor_source_sha256=smoke.monitor_source_sha256,
    )

    summary = stage.run()

    assert summary["refused"] == ["feature_limits_not_given:smoke_look"] and stage.envs == []


# ------------------------------------------------------------------ a frozen check (0.5.0)
def _bundle_of_a_revision(tmp_path) -> str:
    """The bundle hash of a development episode of the same program: what a freeze records."""
    stage = _revision(tmp_path / "development")
    return stage.run(ledger=_in_the_window(stage))["bundle_hash"]


def _frozen(tmp_path, bundle_hash, **changes):
    stage = Stage(tmp_path / "check")
    register_motion_reference(stage.root, DRAWER)
    stage.plan = dataclasses.replace(stage.plan, purpose="frozen_check", expected_bundle_hash=bundle_hash, **changes)
    return stage


def test_a_frozen_check_runs_the_frozen_bundle_without_the_ledger_of_the_cycle(tmp_path):
    stage = _frozen(tmp_path, _bundle_of_a_revision(tmp_path))

    summary = stage.run()

    assert summary["valid"] and "refused" not in summary
    assert summary["development_window_started_at"] is None and summary["development_clock_started_at"] is None
    assert summary["motion"]["reference_labels"]  # measured against the motion reference like a development episode


def test_a_frozen_check_runs_after_the_development_window_and_enters_only_the_stage_of_the_checks(tmp_path):
    bundle = _bundle_of_a_revision(tmp_path)
    stage = _frozen(tmp_path, bundle)
    ledger = _in_the_window(stage)
    after = ledger.development_window_ends_at + 60.0
    ledger._clock = lambda: after
    entries = len(ledger.entries)

    summary = stage.run(ledger=ledger)

    # Not a development reset and not a session: the one entry is the start of the stage, with its window.
    assert summary["valid"] and len(ledger.entries) == entries + 1
    entered = ledger.entries[-1]
    assert entered["entry"] == "stage_start" and entered["stage"] == "frozen_checks"
    assert (entered["starts_at"], entered["ends_at"]) == (after, after + 120 * 60)
    assert summary["frozen_checks_window"] == [after, after + 120 * 60]
    assert summary["development_window_started_at"] is None


def test_no_frozen_check_starts_after_the_window_of_the_checks(tmp_path):
    bundle = _bundle_of_a_revision(tmp_path)
    stage = _frozen(tmp_path, bundle)
    ledger = _in_the_window(stage)
    entered = ledger.enter_stage("frozen_checks", note="the first check of the round")
    ledger._clock = lambda: entered["ends_at"] + 1.0

    with pytest.raises(PlanRefused) as refused:
        stage.run(ledger=ledger)

    assert refused.value.reasons == ("ledger:stage_over:frozen_checks",)  # refused before any reset


def test_a_frozen_check_of_another_bundle_than_the_frozen_one_is_refused_before_a_reset(tmp_path):
    stage = _frozen(tmp_path, "0" * 64)

    summary = stage.run()

    assert summary["refused"] == ["bundle_hash_mismatch"]
    assert "evaluation" not in summary and summary.get("started") is not True


def test_a_frozen_check_has_to_name_the_bundle_it_checks(tmp_path):
    stage = Stage(tmp_path)

    with pytest.raises(ValueError, match="expected_bundle_hash"):
        dataclasses.replace(stage.plan, purpose="frozen_check")
    with pytest.raises(ValueError, match="expected_bundle_hash"):
        dataclasses.replace(stage.plan, purpose="frozen_check", expected_bundle_hash="not a digest")


def test_a_frozen_check_needs_the_motion_reference(tmp_path):
    stage = Stage(tmp_path, purpose="host_preflight")
    stage.plan = dataclasses.replace(stage.plan, purpose="frozen_check", expected_bundle_hash="0" * 64)

    assert _refused(stage).reasons == ("motion_reference_not_registered",)


def test_a_plan_can_be_run_again_under_another_name(tmp_path, capsys):
    """A record directory is written once: a second run of a smoke plan needs a name of its own."""
    from friday_agent.libero_episode import main

    code = main(["--plan", "monitor-smoke", "--run-root", str(tmp_path / "run"), "--name", "monitor-smoke-2"])

    told = json.loads(capsys.readouterr().out)
    assert code == 0 and told["launched"] is False
    assert told["plan"]["name"] == "monitor-smoke-2" and told["plan"]["purpose"] == "deployment_smoke"
    assert told["plan"]["program_sha256"] == plans()["monitor-smoke"].program_sha256
    with pytest.raises(SystemExit):
        main(["--plan", "monitor-smoke", "--run-root", str(tmp_path / "run"), "--name", "../elsewhere"])


# ----------------------------------------------------------- skill models and scene variations
def _planned(stage: Stage, **changes) -> EpisodePlan:
    """The plan of the stage with the skill model of ``test_skill_model`` (the fake arm: raise, then press)."""
    from friday_agent.isolation.planner import Bounds
    from test_skill_model import PROGRAM as FUNCTIONS
    from test_skill_model import model, text_of

    stage.program.write_text(FUNCTIONS, encoding="utf-8")
    declaration = stage.program.with_name("skill_model.json")
    declaration.write_text(text_of(model()), encoding="utf-8")
    fields = dict(
        program_sha256=hashlib.sha256(FUNCTIONS.encode()).hexdigest(),
        skill_model=declaration,
        skill_model_sha256=hashlib.sha256(declaration.read_bytes()).hexdigest(),
        search_ordering="guided",
        search_bounds=Bounds(),
    )
    fields.update(changes)
    return dataclasses.replace(stage.plan, **fields)


def test_a_plan_with_a_skill_model_runs_the_composed_program_under_the_planner(tmp_path):
    stage = Stage(tmp_path)

    summary = stage.run(_planned(stage))

    assert summary["valid"] is True and summary["protocol"]["host_only_keys_in_public_record"] == []
    assert summary["plan"]["search_ordering"] == "guided" and summary["plan"]["search_bounds"]["max_depth"] == 3
    rows = [row["planner"] for row in stage.public() if row.get("event") == "skill_search"]
    assert rows[0]["kind"] == "start" and rows[-1]["kind"] == "end" and rows[-1]["goal_observed"] is True
    assert [list(plan) for plan in rows[-1]["plans"]] == [["raise_arm", "press"], ["press"]]
    program = next(row for row in stage.public() if row.get("event") == "program_end")
    assert program["ok"] is True and program["calls"][-1]["tool"] == "run_skill_model"


def test_the_two_orderings_of_one_hand_over_are_two_bundles(tmp_path):
    first, second = Stage(tmp_path / "a"), Stage(tmp_path / "b")
    guided = first.run(_planned(first))
    neutral = second.run(_planned(second, search_ordering="neutral"))
    assert guided["bundle_hash"] != neutral["bundle_hash"]
    assert guided["plan"]["skill_model_sha256"] == neutral["plan"]["skill_model_sha256"]


def test_a_skill_model_that_is_not_the_named_one_or_cannot_be_composed_is_refused_before_anything_is_built(tmp_path):
    stage = Stage(tmp_path)
    with pytest.raises(PlanRefused) as refused:
        stage.run(_planned(stage, skill_model_sha256="0" * 64))
    assert refused.value.reasons == ("skill_model_is_not_the_one_the_plan_names",) and stage.built == 0
    plan = _planned(stage)
    plan.skill_model.write_text('{"schema": 1}', encoding="utf-8")
    plan = dataclasses.replace(plan, skill_model_sha256=hashlib.sha256(plan.skill_model.read_bytes()).hexdigest())
    with pytest.raises(PlanRefused) as refused:
        stage.run(plan)
    assert refused.value.reasons == ("skill_model_not_usable",) and stage.built == 0


@pytest.mark.parametrize("missing", ["skill_model_sha256", "search_ordering", "search_bounds"])
def test_a_plan_names_all_of_a_skill_model_or_none(tmp_path, missing):
    stage = Stage(tmp_path)
    with pytest.raises(ValueError, match="skill model"):
        _planned(stage, **{missing: None})
    with pytest.raises(ValueError, match="search_ordering"):
        _planned(stage, search_ordering="best")


def test_a_scene_variation_is_named_by_file_digest_and_label_and_checked_before_anything_is_built(tmp_path):
    stage = Stage(tmp_path)
    scene = tmp_path / "variation.bddl"
    scene.write_text("(define (problem variation))", encoding="utf-8")
    digest = hashlib.sha256(scene.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="variation of the scene"):
        dataclasses.replace(stage.plan, scene_variant=scene)
    with pytest.raises(PlanRefused) as refused:
        stage.run(dataclasses.replace(stage.plan, scene_variant=scene, scene_variant_sha256="0" * 64, scene_variant_label="clear"))
    assert refused.value.reasons == ("scene_variant_is_not_the_one_the_plan_names",) and stage.built == 0
    summary = stage.run(dataclasses.replace(stage.plan, scene_variant=scene, scene_variant_sha256=digest, scene_variant_label="clear"))
    assert summary["valid"] is True and summary["plan"]["scene_variant_label"] == "clear"
    # The variation is the host's: neither its file nor its label is in the public record.
    public = json.dumps(stage.public(), default=str)
    assert "variation.bddl" not in public and "scene_variant" not in public


def test_a_perturbation_is_named_by_file_digest_and_label_checked_before_anything_is_built_and_stays_with_the_host(tmp_path):
    stage = Stage(tmp_path)
    spec = tmp_path / "slip.json"
    told = {"kind": "carried_object_set_down", "object": "thing_1", "lifted_m": 0.1, "moved_m": 0.03, "offset_xy": [0.0, 0.0], "note": "a recovery branch"}
    spec.write_text(json.dumps(told), encoding="utf-8")
    digest = hashlib.sha256(spec.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="perturbation"):
        dataclasses.replace(stage.plan, perturbation=spec)
    with pytest.raises(PlanRefused) as refused:
        stage.run(dataclasses.replace(stage.plan, perturbation=spec, perturbation_sha256="0" * 64, perturbation_label="slip"))
    assert refused.value.reasons == ("perturbation_is_not_the_one_the_plan_names",) and stage.built == 0
    broken = tmp_path / "broken.json"
    broken.write_text(json.dumps({**told, "kind": "push"}), encoding="utf-8")
    with pytest.raises(PlanRefused) as refused:
        stage.run(dataclasses.replace(stage.plan, perturbation=broken, perturbation_sha256=hashlib.sha256(broken.read_bytes()).hexdigest(), perturbation_label="slip"))
    assert refused.value.reasons == ("perturbation_not_usable",) and stage.built == 0

    summary = stage.run(dataclasses.replace(stage.plan, perturbation=spec, perturbation_sha256=digest, perturbation_label="slip"))

    assert summary["valid"] is True and summary["plan"]["perturbation_label"] == "slip" and summary["perturbation"]["label"] == "slip"
    # The stand-in scene never meets the condition: the run is a valid episode and says that the registered change was not made.
    assert summary["registered_change"] == ("applied" if summary["perturbation"].get("applied") is not None else "not_applied")
    # It is the host's: neither its file, its label nor its kind is in the public record.
    public = json.dumps(stage.public(), default=str)
    assert "slip" not in public and "perturbation" not in public and "carried_object_set_down" not in public
    # And it is configuration of the run, not part of the bundle: the same bundle with and without it.
    plain = Stage(tmp_path / "plain")
    plain_summary = plain.run(plain.plan)
    assert plain_summary["bundle_hash"] == summary["bundle_hash"]
    # A run without a registered perturbation says nothing of one.
    assert "registered_change" not in plain_summary and "perturbation" not in plain_summary


def test_the_registry_of_a_scene_variation_changes_the_task_definition_and_nothing_else(tmp_path):
    inner = FakeTaskRegistry(tmp_path / "hidden_task_definition.bddl")
    registry = libero_episode.SceneVariantRegistry(inner, tmp_path / "variation.bddl")
    resolved = registry.resolve(inner.metadata.task_ref)
    assert resolved.bddl_path == tmp_path / "variation.bddl"
    assert dataclasses.replace(resolved, bddl_path=inner.metadata.bddl_path) == inner.metadata
    assert registry.metadata is inner.metadata  # everything else is the suite's


def test_saved_starts_of_a_scene_variation_replace_the_suites_own_and_nothing_else(tmp_path):
    """Framework 0.29.0: a registered variation of the scene may be a file of saved start states of the suite's own definition."""
    inner = FakeTaskRegistry(tmp_path / "hidden_task_definition.bddl")
    starts = tmp_path / "starts.npy"
    np.save(starts, np.array([[0.31], [0.32]]), allow_pickle=False)
    registry = libero_episode.scene_registry(inner, starts)

    assert isinstance(registry, libero_episode.SavedStartsRegistry)
    resolved = registry.resolve(inner.metadata.task_ref)
    # The definition, the language and the goal are the suite's; the count is the file's, as upstream's adapter checks it.
    assert resolved.bddl_path == inner.metadata.bddl_path and resolved.init_state_count == 2
    assert dataclasses.replace(resolved, init_state_count=inner.metadata.init_state_count) == inner.metadata
    assert registry.get_init_states(inner.metadata.task_ref).tolist() == [[0.31], [0.32]]
    # Another definition file is the variation it always was.
    assert isinstance(libero_episode.scene_registry(inner, tmp_path / "variation.bddl"), libero_episode.SceneVariantRegistry)
    # States of another width are not the suite's states, and a file that is not such an array is refused.
    np.save(tmp_path / "wide.npy", np.zeros((2, 5)), allow_pickle=False)
    with pytest.raises(ValueError, match="the suite's own have 1"):
        libero_episode.scene_registry(inner, tmp_path / "wide.npy").get_init_states(inner.metadata.task_ref)
    np.save(tmp_path / "flat.npy", np.zeros(4), allow_pickle=False)
    with pytest.raises(ValueError, match="two-dimensional"):
        libero_episode.scene_registry(inner, tmp_path / "flat.npy").resolve(inner.metadata.task_ref)


def test_a_constructed_task_has_a_name_and_an_instruction_of_its_own_on_the_scene_and_the_starts_it_is_built_from(tmp_path):
    """Framework 0.32.0 (the user's decision of 2026-11-26, PROJECT.md D73: a task on the scene of one of the suite's own, with another
    goal, "Label this as a constructed task"): the definition file, the name and the instruction are the constructed task's; the suite,
    the number and the saved starts are those of the task it is built from."""
    inner = FakeTaskRegistry(tmp_path / "hidden_task_definition.bddl")
    registry = libero_episode.ConstructedTaskRegistry(inner, tmp_path / "constructed.bddl", task_name="put_the_box_there", language="put the box there")

    resolved = registry.resolve(inner.metadata.task_ref)

    assert (resolved.bddl_path, resolved.task_name, resolved.language) == (tmp_path / "constructed.bddl", "put_the_box_there", "put the box there")
    assert dataclasses.replace(resolved, bddl_path=inner.metadata.bddl_path, task_name=inner.metadata.task_name, language=inner.metadata.language) == inner.metadata
    assert resolved.task_ref == inner.metadata.task_ref
    assert registry.get_init_states(inner.metadata.task_ref) is inner.get_init_states(inner.metadata.task_ref)


def test_a_plan_names_a_constructed_task_whole_or_not_at_all(tmp_path):
    stage = Stage(tmp_path)
    definition = tmp_path / "constructed.bddl"
    definition.write_text("(define (problem constructed))", encoding="utf-8")
    digest = hashlib.sha256(definition.read_bytes()).hexdigest()
    named = dict(task_name="put_the_box_there", constructed_from="fake", instruction="put the box there", constructed_definition=definition, constructed_definition_sha256=digest)

    plan = dataclasses.replace(stage.plan, **named)

    assert plan.constructed is True and stage.plan.constructed is False
    told = plan.describe()
    assert (told["task_name"], told["constructed_from"], told["instruction"]) == ("put_the_box_there", "fake", "put the box there")
    for missing in ("constructed_from", "instruction"):
        with pytest.raises(ValueError, match="constructed task"):
            dataclasses.replace(stage.plan, **{**named, missing: None})
    assert told["constructed_definition"] == str(definition) and told["constructed_definition_sha256"] == digest
    for missing in ("constructed_definition", "constructed_definition_sha256"):
        with pytest.raises(ValueError, match="definition file"):
            dataclasses.replace(stage.plan, **{**named, missing: None})
    with pytest.raises(ValueError, match="definition file"):
        dataclasses.replace(stage.plan, constructed_definition=definition, constructed_definition_sha256=digest)   # a definition and no task
    # Its scene is varied by saved starts the host set up, not by another definition file: the definition is the task's own.
    starts = dict(scene_variant=tmp_path / "starts.npy", scene_variant_sha256="0" * 64, scene_variant_label="a trial", init_mode="saved")
    assert dataclasses.replace(stage.plan, **named, **starts).constructed is True
    with pytest.raises(ValueError, match="saved starts"):
        dataclasses.replace(stage.plan, **named, **{**starts, "scene_variant": tmp_path / "another.bddl"})
    with pytest.raises(ValueError, match="name of its own"):
        dataclasses.replace(stage.plan, **{**named, "task_name": "fake"})
    with pytest.raises(ValueError, match="instruction"):
        dataclasses.replace(stage.plan, **{**named, "instruction": "  "})
    # What a plan is built from, its definition and its instruction are the host's, like the variation of the scene.
    assert {"constructed_from", "instruction", "constructed_definition", "constructed_definition_sha256"} <= libero_episode.HOST_ONLY_KEYS


def test_the_registry_of_a_plan_is_a_constructed_task_only_when_the_plan_says_what_it_is_built_from(tmp_path):
    inner = FakeTaskRegistry(tmp_path / "hidden_task_definition.bddl")
    stage = Stage(tmp_path / "stage")
    definition = tmp_path / "constructed.bddl"
    definition.write_text("(define (problem constructed))", encoding="utf-8")
    digest = hashlib.sha256(definition.read_bytes()).hexdigest()
    scene = dict(scene_variant=definition, scene_variant_sha256=digest, scene_variant_label="a variation")
    source = inner.metadata
    plan = dataclasses.replace(stage.plan, task_name="put_the_box_there", constructed_from=source.task_name, instruction="put the box there", constructed_definition=definition, constructed_definition_sha256=digest)

    registry = libero_episode.registry_of(plan, inner, source)

    assert isinstance(registry, libero_episode.ConstructedTaskRegistry)
    resolved = registry.resolve(source.task_ref)
    assert (resolved.task_name, resolved.language, resolved.bddl_path) == ("put_the_box_there", "put the box there", definition)
    with pytest.raises(PlanRefused) as refused:
        libero_episode.registry_of(dataclasses.replace(plan, constructed_from="another_task"), inner, source)
    assert refused.value.reasons == (f"constructed_from_differs:{source.task_name}",)
    # A variation of the scene alone, and a plan that names none, are what they were.
    assert isinstance(libero_episode.registry_of(dataclasses.replace(stage.plan, **scene), inner, source), libero_episode.SceneVariantRegistry)
    assert libero_episode.registry_of(stage.plan, inner, source) is inner


def test_a_constructed_task_starts_from_saved_starts_the_host_set_up_and_keeps_its_own_definition(tmp_path):
    """A trial of a learning cycle on a constructed task: the host sets up a scene (saved starts), and the goal and the instruction stay the task's."""
    inner = FakeTaskRegistry(tmp_path / "hidden_task_definition.bddl")
    stage = Stage(tmp_path / "stage")
    definition = tmp_path / "constructed.bddl"
    definition.write_text("(define (problem constructed))", encoding="utf-8")
    own = inner.get_init_states(inner.metadata.task_ref)
    np.save(tmp_path / "starts.npy", np.asarray(own)[:1] + 1.0)
    source = inner.metadata
    plan = dataclasses.replace(
        stage.plan, task_name="put_the_box_there", constructed_from=source.task_name, instruction="put the box there", init_mode="saved",
        constructed_definition=definition, constructed_definition_sha256=hashlib.sha256(definition.read_bytes()).hexdigest(),
        scene_variant=tmp_path / "starts.npy", scene_variant_sha256=hashlib.sha256((tmp_path / "starts.npy").read_bytes()).hexdigest(), scene_variant_label="a trial",
    )

    registry = libero_episode.registry_of(plan, inner, source)

    resolved = registry.resolve(source.task_ref)
    assert (resolved.task_name, resolved.language, resolved.bddl_path, resolved.init_state_count) == ("put_the_box_there", "put the box there", definition, 1)
    assert np.array_equal(registry.get_init_states(source.task_ref), np.asarray(own)[:1] + 1.0)


def test_the_definition_of_a_constructed_task_is_checked_before_anything_is_built(tmp_path):
    stage = Stage(tmp_path)
    definition = tmp_path / "constructed.bddl"
    definition.write_text("(define (problem constructed))", encoding="utf-8")
    named = dict(task_name="put_the_box_there", constructed_from="fake", instruction="put the box there", constructed_definition=definition)
    with pytest.raises(PlanRefused) as refused:
        stage.run(dataclasses.replace(stage.plan, **named, constructed_definition_sha256="0" * 64))
    assert refused.value.reasons == ("constructed_definition_is_not_the_one_the_plan_names",) and stage.built == 0
    with pytest.raises(PlanRefused) as refused:
        stage.run(dataclasses.replace(stage.plan, **{**named, "constructed_definition": tmp_path / "gone.bddl"}, constructed_definition_sha256="0" * 64))
    assert refused.value.reasons == ("constructed_definition_not_readable",)


def test_constructed_tasks_registered_on_the_host_are_plans_like_any_other(tmp_path, monkeypatch):
    """A constructed task is the host's: its definition file is no file of the repository. The host names it in a file of its own, and
    every command that takes a plan by name then knows it."""
    definition = tmp_path / "constructed.bddl"
    definition.write_text("(define (problem constructed))", encoding="utf-8")
    digest = hashlib.sha256(definition.read_bytes()).hexdigest()
    entry = {"name": "box-there", "built_on": "bowl-on-plate-collection", "task_name": "put_the_box_there", "instruction": "Put the box there",
             "definition": str(definition), "definition_sha256": digest, "note": "a constructed task of the tests"}
    listed = tmp_path / "plans.json"
    listed.write_text(json.dumps([entry]))
    before = libero_episode.plans()
    assert "box-there" not in before and libero_episode.host_plans_file() is None

    monkeypatch.setenv(libero_episode.HOST_PLANS_VARIABLE, str(listed))

    plan, base = libero_episode.plans()["box-there"], before["bowl-on-plate-collection"]
    assert libero_episode.host_plans_file() == listed
    assert (plan.task_name, plan.constructed_from, plan.instruction, plan.constructed_definition, plan.constructed_definition_sha256) == ("put_the_box_there", base.task_name, "Put the box there", definition, digest)
    assert (plan.suite, plan.task_id, plan.init_mode, plan.program, plan.step_budget) == (base.suite, base.task_id, base.init_mode, base.program, base.step_budget)
    assert {name: told for name, told in libero_episode.plans().items() if name != "box-there"} == before
    for wrong, words in (({"name": "bowl-on-plate-collection"}, "names a plan of the framework"), ({"built_on": "no-such-plan"}, "is built on a plan of the framework")):
        listed.write_text(json.dumps([{**entry, **wrong}]))
        with pytest.raises(ValueError, match=words):
            libero_episode.plans()


def test_a_plan_restores_saved_starts_only_in_the_mode_that_restores_saved_states(tmp_path):
    stage = Stage(tmp_path)
    starts = tmp_path / "starts.npy"
    np.save(starts, np.array([[0.31]]), allow_pickle=False)
    named = {"scene_variant": starts, "scene_variant_sha256": hashlib.sha256(starts.read_bytes()).hexdigest(), "scene_variant_label": "moved"}

    assert dataclasses.replace(stage.plan, **named).scene_variant == starts
    with pytest.raises(ValueError, match="init_mode saved"):
        dataclasses.replace(stage.plan, init_mode="seeded", **named)


# ------------------------------------------------------------------ the planner that checks collisions (framework 0.19.0)
# The user's instruction of 2026-11-19, about 23:50 CST (PROJECT.md D60): "Use the existing ASPIRE interfaces and
# cuRobo where suitable", "Compare frozen versions under the same backend and resource limits". A plan names the
# backend; an episode whose plan names none is built as before.
CARRY = """
state = get_robot_state()
goal = state.end_effector_poses["primary"]
bottle = {"shape": "cylinder", "bottom": [0.60, 0.20, 0.10], "top": [0.60, 0.20, 0.30], "radius": 0.035}
plan = plan_motion(goal, carried=[bottle], hold_orientation=True)
sent = None
if plan.ok:
    sent = execute_trajectory(plan.trajectory)
result = {"ok": plan.ok, "status": plan.diagnostics["motion"]["status"], "kind": plan.diagnostics["motion"].get("kind"),
          "sent": None if sent is None else [sent.ok, sent.steps_executed]}
"""


class Planner:
    """In place of the client of the planning service: answers a path from where the arm is, or what it is told to."""

    def __init__(self, answer="path") -> None:
        self.answer, self.asked = answer, []
        self._extension = {}

    def extended(self, **extension):
        import contextlib

        @contextlib.contextmanager
        def block():
            self._extension = extension
            try:
                yield
            finally:
                self._extension = {}

        return block()

    def plan_to_pose(self, robot_state, target_pose, **options):
        from cap_harness.contracts import PlanResult, Trajectory
        from cap_harness.errors import ApiError, ErrorCode

        self.asked.append({**self._extension, "points": len(options["scene"].point_cloud.points)})
        if self.answer != "path":
            told = {"status": "refused", "kind": self.answer}
            return PlanResult(ok=False, error=ApiError(code=ErrorCode.PLANNING_FAILED, message="no path", details={"motion": told}), diagnostics={"motion": told})
        start = np.array(robot_state.joint_positions["primary"], dtype=np.float64)
        way = np.stack([start + np.eye(len(start))[0] * 0.012 * index for index in range(1, 5)])
        trajectory = Trajectory(joint_positions=way, dt_s=0.05, joint_names=robot_state.joint_names["primary"], planner="curobo_v2_pose", collision_aware=True, expected_start=robot_state, embodiment=robot_state.embodiment, gripper_positions=np.full(len(way), robot_state.gripper_positions["primary"]))
        return PlanResult(ok=True, trajectory=trajectory, diagnostics={"motion": {"status": "validated", "waypoints": len(way)}})


def _carrying(tmp_path, **plan_changes):
    stage = Stage(tmp_path)
    stage.program.write_text(CARRY, encoding="utf-8")
    plan = dataclasses.replace(stage.plan, program_sha256=hashlib.sha256(CARRY.encode()).hexdigest(), **plan_changes)
    return stage, plan


def test_a_plan_that_names_the_planner_is_refused_while_its_service_does_not_answer(tmp_path):
    stage, plan = _carrying(tmp_path, motion_backend="curobo")
    built: list[str] = []

    with pytest.raises(PlanRefused) as refused:
        stage.run(plan, motion_url="http://motion", build_motion=lambda url: built.append(url) or Planner())

    assert refused.value.reasons == ("provider_does_not_answer:motion",) and built == [] and stage.built == 0


def test_an_episode_with_the_planner_checks_a_carried_thing_and_sends_the_path_through_the_gate(tmp_path):
    stage, plan = _carrying(tmp_path, motion_backend="curobo")
    stage.answering.add("motion")
    planner = Planner()

    summary = stage.run(plan, motion_url="http://motion", build_motion=lambda url: planner)

    assert summary["valid"] is True and summary["services"]["motion"] == "http://motion" and summary["plan"]["motion_backend"] == "curobo"
    assert len(planner.asked) == 1 and len(planner.asked[0]["carried"]) == 1 and planner.asked[0]["hold_orientation"] is True
    rows = stage.public()
    calls = [row for row in rows if row.get("event") == "provider_call" and row["provider"] == "curobo"]
    assert len(calls) == 1 and calls[0]["method"] == "plan_to_pose" and calls[0]["ok"] is True
    plans = [row for row in rows if row.get("event") == "motion_plan"]
    sent = [row for row in rows if row.get("event") == "motion_execution"]
    assert [(row["status"], row["carried"], row["hold_orientation"]) for row in plans] == [("validated", 1, True)]
    # The stand-in planner's four waypoints are 0.012 rad apart: they are sent in twelve steps of 0.004 rad, none above the limit of 0.005 (framework 0.19.1).
    assert [(row["planned_waypoints"], row["waypoints"], row["step_limit_rad"]) for row in plans] == [(4, 12, 0.005)]
    assert [(row["issued"], row["collision_aware"], row["outcome"], row["steps"], row["waypoints"]) for row in sent] == [(True, True, "completed", 12, 12)]
    assert sent[0]["trajectory_sha256"] == plans[0]["trajectory_sha256"] and len(stage.envs[0].actions) >= 12 + 2


def test_a_refusal_of_the_planner_reaches_the_program_and_no_step_is_sent(tmp_path):
    stage, plan = _carrying(tmp_path, motion_backend="curobo")
    stage.answering.add("motion")

    summary = stage.run(plan, motion_url="http://motion", build_motion=lambda url: Planner("goal_scene_collision"))

    assert summary["valid"] is True
    rows = stage.public()
    assert [(row["status"], row["kind"]) for row in rows if row.get("event") == "motion_plan"] == [("refused", "goal_scene_collision")]
    assert not [row for row in rows if row.get("event") == "motion_execution"]
    assert len(stage.envs[0].actions) == 2  # the settle steps of the reset and nothing more


def test_an_episode_whose_plan_names_no_planner_is_built_as_before(tmp_path):
    stage, plan = _carrying(tmp_path)
    built: list[str] = []

    summary = stage.run(plan, motion_url="http://motion", build_motion=lambda url: built.append(url) or Planner())

    # The service is neither asked whether it answers nor built; the program's request is unknown, not refused.
    assert built == [] and "motion" not in summary["services"] and summary["plan"]["motion_backend"] is None
    rows = stage.public()
    assert [(row["status"], row["kind"]) for row in rows if row.get("event") == "motion_plan"] == [("unknown", "not_configured")]
    assert not [row for row in rows if row.get("event") == "provider_call" and row["provider"] == "curobo"]


def test_a_plan_names_its_backend_and_its_search_policy_in_the_forms_that_exist(tmp_path):
    from friday_agent.isolation.planner import SearchPolicy

    stage = Stage(tmp_path)
    for bad in ({"motion_backend": "ompl"}, {"motion_backend": True}, {"search_policy": {"version": 2, "max_validations": 8}}, {"search_policy": 2}):
        with pytest.raises(ValueError):
            dataclasses.replace(stage.plan, **bad)  # a backend is one that exists; a policy is a SearchPolicy
    told = dataclasses.replace(stage.plan, motion_backend="curobo", search_policy=SearchPolicy(version=2, max_validations=8)).describe()
    assert told["motion_backend"] == "curobo" and told["search_policy"] == {"version": 2, "max_validations": 8}


# ------------------------------------------------------------------ a registered fault of an interface (framework 0.20.0)
# The user's instruction of 2026-11-20, about 15:40 CST (PROJECT.md D61): "Use a small set that exercises the relevant
# failure branch", "Keep the current collision model fixed for this learning comparison". A fault is configuration of a
# run, like a perturbation of the scene: the host's, outside the bundle, and in no public row.
FAULT = {"kind": "checking_planner_silent_while_carrying", "until": "end_of_episode", "wait_s": 0.0, "note": "no answer while a thing is carried"}


def test_a_fault_of_the_interface_is_named_by_file_digest_and_label_needs_the_planner_and_stays_with_the_host(tmp_path):
    from friday_agent.interface_fault import InterfaceFault

    stage, plan = _carrying(tmp_path, motion_backend="curobo")
    stage.answering.add("motion")
    spec = tmp_path / "quiet.json"
    spec.write_text(json.dumps(FAULT), encoding="utf-8")
    digest = hashlib.sha256(spec.read_bytes()).hexdigest()
    named = {"interface_fault": spec, "interface_fault_sha256": digest, "interface_fault_label": "f-quiet-case"}
    with pytest.raises(ValueError, match="fault of an interface by its file, its digest and its label"):
        dataclasses.replace(plan, interface_fault=spec)
    with pytest.raises(ValueError, match="planner that checks collisions"):
        dataclasses.replace(stage.plan, **named)  # a plan that names no backend has no planner to be silent
    with pytest.raises(PlanRefused) as refused:
        stage.run(dataclasses.replace(plan, **{**named, "interface_fault_sha256": "0" * 64}), motion_url="http://motion", build_motion=lambda url: Planner())
    assert refused.value.reasons == ("interface_fault_is_not_the_one_the_plan_names",) and stage.built == 0
    broken = tmp_path / "broken.json"
    broken.write_text(json.dumps({**FAULT, "until": "tomorrow"}), encoding="utf-8")
    with pytest.raises(PlanRefused) as refused:
        stage.run(
            dataclasses.replace(plan, **{**named, "interface_fault": broken, "interface_fault_sha256": hashlib.sha256(broken.read_bytes()).hexdigest()}),
            motion_url="http://motion",
            build_motion=lambda url: Planner(),
        )
    assert refused.value.reasons == ("interface_fault_not_usable",) and stage.built == 0
    planner = Planner()

    summary = stage.run(dataclasses.replace(plan, **named), motion_url="http://motion", build_motion=lambda url: planner)

    assert summary["valid"] is True and summary["plan"]["interface_fault_label"] == "f-quiet-case"
    assert summary["plan"]["interface_fault"] == str(spec)
    # The client of the episode was given the fault of the registered file (the real client asks it before every request: test_motion).
    assert isinstance(planner.fault, InterfaceFault) and planner.fault.spec.to_mapping() == FAULT
    # The stand-in planner does not ask it, and this program is no skill model: nothing started and nothing was silenced.
    assert summary["interface_fault"] == {"label": "f-quiet-case", "started": None, "ended": None, "requests": 0, "silenced": 0, "listener_failures": 0}
    assert summary["host_listener"] == {"failures": 0, "first": None}  # framework 0.20.1: the fault's listener never failed
    # It is the host's: neither its file, its label nor its kind is in the public record.
    public = json.dumps(stage.public(), default=str)
    assert "f-quiet-case" not in public and "interface_fault" not in public and "checking_planner_silent" not in public and "quiet.json" not in public
    # And it is configuration of the run, not part of the bundle: the same bundle with and without it.
    plain_stage, plain_plan = _carrying(tmp_path / "plain", motion_backend="curobo")
    plain_stage.answering.add("motion")
    plain_planner = Planner()
    plain_summary = plain_stage.run(plain_plan, motion_url="http://motion", build_motion=lambda url: plain_planner)
    assert plain_summary["bundle_hash"] == summary["bundle_hash"]
    assert "interface_fault" not in plain_summary and getattr(plain_planner, "fault", None) is None


def test_a_listener_that_failed_is_in_the_summary_and_the_fault_it_drives_is_marked(tmp_path, monkeypatch):
    # The user's instruction of 2026-11-21, 20:23 CST (PROJECT.md D62, item 2): "If the host listener that stages a test
    # fails, make that failure visible to the evaluator." (framework 0.20.1)
    real = libero_episode.run_episode
    failure = {"row": {"kind": "step", "index": 0, "skill": "relocate"}, "exception_type": "RuntimeError", "message": "boom"}
    handed = []

    def failing(**options):
        handed.append(options.get("on_planner_note"))
        return dataclasses.replace(real(**options), listener_failures=(failure, failure))

    monkeypatch.setattr(libero_episode, "run_episode", failing)
    stage, plan = _carrying(tmp_path, motion_backend="curobo")
    stage.answering.add("motion")
    spec = tmp_path / "quiet.json"
    spec.write_text(json.dumps({**FAULT, "until": "end_of_skill"}), encoding="utf-8")
    named = {"interface_fault": spec, "interface_fault_sha256": hashlib.sha256(spec.read_bytes()).hexdigest(), "interface_fault_label": "f-quiet-case"}

    summary = stage.run(dataclasses.replace(plan, **named), motion_url="http://motion", build_motion=lambda url: Planner())

    assert handed and handed[0] is not None  # the fault's listener was handed to the episode
    assert summary["valid"] is True  # the episode is what it is
    assert summary["host_listener"] == {"failures": 2, "first": failure}
    assert summary["interface_fault"]["listener_failures"] == 2
    assert "boom" not in json.dumps(stage.public(), default=str)
    # A run with a listener that never failed says so; a run without a listener says nothing.
    monkeypatch.setattr(libero_episode, "run_episode", real)
    quiet_stage, quiet_plan = _carrying(tmp_path / "quiet", motion_backend="curobo")
    quiet_stage.answering.add("motion")
    quiet = quiet_stage.run(dataclasses.replace(quiet_plan, **named), motion_url="http://motion", build_motion=lambda url: Planner())
    assert quiet["host_listener"] == {"failures": 0, "first": None} and quiet["interface_fault"]["listener_failures"] == 0
    plain_stage, plain_plan = _carrying(tmp_path / "plain", motion_backend="curobo")
    plain_stage.answering.add("motion")
    assert "host_listener" not in plain_stage.run(plain_plan, motion_url="http://motion", build_motion=lambda url: Planner())
