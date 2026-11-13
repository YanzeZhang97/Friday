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
target[0] = target[0] + 0.1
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

    def build_adapter(self, plan, *, sink, recorder):
        self.built += 1
        registry = FakeTaskRegistry(self.root / "hidden_task_definition.bddl")

        def factory(**options):
            env = FakeNativeEnv(horizon=options["horizon"], success_from_step=self.success_from_step)
            self.envs.append(env)
            return env

        adapter = GatedLiberoAdapter(
            registry=registry, env_factory=factory, sink=sink, limits=plan.limits, recorder=recorder, mode="collection_only"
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
