"""A registered perturbation of an episode: one thing the host does to the scene, once, and only the host knows."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from types import SimpleNamespace

import numpy as np
import pytest

from friday_agent import libero_episode, skill_round
from friday_agent.adapters.fake import FakeNativeEnv, MemoryHostSink
from friday_agent.adapters.libero_runtime import GatedNativeEnv
from friday_agent.lifecycle import EpisodeLifecycle, LifecycleLimits
from friday_agent.perturbation import KINDS, Perturbation, PerturbationSpec, load_spec

SPEC = {
    "kind": "carried_object_set_down",
    "object": "thing_1",
    "lifted_m": 0.10,
    "moved_m": 0.03,
    "offset_xy": [0.0, 0.0],
    "note": "a carried thing leaves the hand once and comes to stand below",
}
START = np.array([0.40, -0.05, 0.90, 1.0, 0.0, 0.0, 0.0])
HOLD = np.zeros(8)


class _Sim:
    """As much of a simulator as a perturbation touches: the free joint of one object among other entries."""

    def __init__(self) -> None:
        self.qpos = np.zeros(20)
        self.qvel = np.zeros(19)
        self.qpos[12:19] = START  # after the entries a fake environment uses for its own joints
        self.qvel[11:17] = 0.5
        self.forwarded = 0
        self.model = SimpleNamespace(get_joint_qpos_addr=self._qpos_addr, get_joint_qvel_addr=self._qvel_addr)
        self.data = SimpleNamespace(qpos=self.qpos, qvel=self.qvel)

    def _qpos_addr(self, name: str):
        if name != "thing_1_joint0":
            raise ValueError(name)
        return (12, 19)

    def _qvel_addr(self, name: str):
        return (11, 17)

    def forward(self) -> None:
        self.forwarded += 1

    def carry(self, x: float, y: float, z: float, tilt: float = 0.2) -> None:
        self.qpos[12:15] = (x, y, z)
        self.qpos[15:19] = (np.cos(tilt / 2), np.sin(tilt / 2), 0.0, 0.0)
        self.qvel[11:17] = 0.5


def _perturbation(**changes) -> Perturbation:
    return Perturbation(PerturbationSpec.from_mapping({**SPEC, **changes}))


# ------------------------------------------------------------------------------- the specification
def test_a_specification_has_exactly_its_fields_and_says_what_it_is_for():
    spec = PerturbationSpec.from_mapping(SPEC)

    assert spec.kind in KINDS and spec.offset_xy == (0.0, 0.0) and spec.to_mapping() == SPEC
    for change in (
        {"kind": "push"},
        {"object": ""},
        {"object": "../x"},
        {"lifted_m": "0.1"},
        {"moved_m": float("nan")},
        {"offset_xy": [0.0]},
        {"offset_xy": "0,0"},
        {"note": " "},
    ):
        with pytest.raises(ValueError):
            PerturbationSpec.from_mapping({**SPEC, **change})
    for mapping in ({key: value for key, value in SPEC.items() if key != "note"}, {**SPEC, "step": 400}, [SPEC]):
        with pytest.raises(ValueError, match="exactly"):
            PerturbationSpec.from_mapping(mapping)


def test_a_registered_file_is_read_as_a_specification_or_refused(tmp_path):
    path = tmp_path / "slip.json"
    path.write_text(json.dumps(SPEC), encoding="utf-8")
    assert load_spec(path) == PerturbationSpec.from_mapping(SPEC)
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="not JSON"):
        load_spec(path)


# ------------------------------------------------- a standing object shifted at a step (framework 0.10.0)
SHIFT = {
    "kind": "standing_object_shifted",
    "object": "thing_1",
    "at_native_step": 5,
    "offset_xy": [0.08, 0.0],
    "note": "a standing thing is displaced once while nothing handles it",
}


def _shift(**changes) -> Perturbation:
    return Perturbation(PerturbationSpec.from_mapping({**SHIFT, **changes}))


def _rest(sim: _Sim) -> None:
    sim.qvel[11:17] = 0.0


def test_the_second_kind_has_its_own_entries_and_the_first_keeps_its_own():
    spec = PerturbationSpec.from_mapping(SHIFT)

    assert spec.kind in KINDS and spec.at_native_step == 5 and spec.lifted_m is None and spec.moved_m is None
    assert spec.to_mapping() == SHIFT and PerturbationSpec.from_mapping(SPEC).to_mapping() == SPEC
    for change in ({"at_native_step": 0}, {"at_native_step": 5.0}, {"at_native_step": "5"}, {"at_native_step": True}, {"offset_xy": [0.08]}, {"note": ""}):
        with pytest.raises(ValueError):
            PerturbationSpec.from_mapping({**SHIFT, **change})
    # The entries of one kind are not those of the other.
    for mapping in ({**SHIFT, "lifted_m": 0.1}, {**SPEC, "at_native_step": 5}, {**SPEC, "kind": "standing_object_shifted"}):
        with pytest.raises(ValueError, match="exactly"):
            PerturbationSpec.from_mapping(mapping)
    with pytest.raises(ValueError, match="one of"):
        PerturbationSpec.from_mapping({**SHIFT, "kind": "push"})


def test_a_standing_object_is_shifted_once_at_its_step_and_keeps_its_height_and_orientation():
    sim, perturbation = _Sim(), _shift()
    inner = SimpleNamespace(sim=sim)
    _rest(sim)

    assert perturbation.after_step(inner, 1) is None  # the pose it starts from
    for step in (2, 3, 4):
        assert perturbation.after_step(inner, step) is None and sim.forwarded == 0  # before its step nothing happens

    told = perturbation.after_step(inner, 5)

    assert told is not None and (told["kind"], told["object"], told["native_step"]) == ("standing_object_shifted", "thing_1", 5)
    assert sim.qpos[12:19].tolist() == pytest.approx([0.48, -0.05, 0.90, 1.0, 0.0, 0.0, 0.0])
    assert not sim.qvel[11:17].any() and sim.forwarded == 1
    assert not sim.qpos[:12].any() and not sim.qpos[19:].any() and not sim.qvel[:11].any() and not sim.qvel[17:].any()
    assert told["pose_before"][:3] == pytest.approx([0.40, -0.05, 0.90]) and told["pose_after"][:3] == pytest.approx([0.48, -0.05, 0.90])
    assert perturbation.applied == told
    assert perturbation.after_step(inner, 6) is None and sim.forwarded == 1  # once


def test_the_shift_waits_while_the_object_is_lifted_or_moving_and_takes_the_pose_it_has_then():
    sim, perturbation = _Sim(), _shift(offset_xy=[0.0, -0.06])
    inner = SimpleNamespace(sim=sim)
    _rest(sim)
    perturbation.after_step(inner, 1)
    sim.carry(0.45, 0.10, 1.04)  # in a hand at its step: lifted and moving

    assert perturbation.after_step(inner, 5) is None and perturbation.after_step(inner, 6) is None and sim.forwarded == 0
    sim.qpos[12:15] = (0.50, 0.20, 0.901)  # set down somewhere else, upright about another axis, still settling
    sim.qpos[15:19] = (np.cos(0.4), 0.0, 0.0, np.sin(0.4))
    sim.qvel[11:17] = 0.2
    assert perturbation.after_step(inner, 7) is None and sim.forwarded == 0
    _rest(sim)

    told = perturbation.after_step(inner, 8)

    # From where it stands now, with the height and the orientation it has now.
    assert told is not None and told["native_step"] == 8
    assert sim.qpos[12:19].tolist() == pytest.approx([0.50, 0.14, 0.901, np.cos(0.4), 0.0, 0.0, np.sin(0.4)])


def test_a_shift_is_registered_with_a_situation_like_the_first_kind(tmp_path):
    file = tmp_path / "shift.json"
    file.write_text(json.dumps(SHIFT), encoding="utf-8")

    told = skill_round.register_cases(
        tmp_path,
        "round-x",
        situations={"shifted": {"variation": "v", "intent": "i", "scene": None, "perturbation": str(file)}},
        cases={"p-1": {"situation": "shifted", "seed": 3, "group": "validation"}},
        by="operator",
        note="n",
    )

    assert told["situations"]["shifted"]["perturbation_sha256"] == hashlib.sha256(file.read_bytes()).hexdigest()
    start = skill_round.case_start(tmp_path, "round-x", "p-1", groups=("validation",))["start"]
    assert start["perturbation"] == file and start["perturbation_label"] == "shifted" and load_spec(start["perturbation"]).at_native_step == 5


# ------------------------------------------------------------------------------------ what it does
def test_nothing_happens_until_the_object_is_lifted_and_moved_and_then_it_stands_below_once():
    sim, perturbation = _Sim(), _perturbation()
    inner = SimpleNamespace(sim=sim)

    assert perturbation.after_step(inner, 1) is None  # the first step after a reset: the pose it starts from
    sim.carry(0.40, -0.05, 1.03)  # lifted, not moved
    assert perturbation.after_step(inner, 2) is None
    sim.carry(0.44, -0.05, 0.95)  # moved, not lifted enough
    assert perturbation.after_step(inner, 3) is None and sim.forwarded == 0
    sim.carry(0.43, -0.03, 1.04)

    told = perturbation.after_step(inner, 4)

    assert told is not None and (told["kind"], told["object"], told["native_step"]) == ("carried_object_set_down", "thing_1", 4)
    assert told["rise_m"] == pytest.approx(0.14) and told["moved_m"] == pytest.approx(np.hypot(0.03, 0.02))
    # Below where it was, at the height and the orientation it started with, at rest; nothing else is touched.
    assert sim.qpos[12:19].tolist() == pytest.approx([0.43, -0.03, 0.90, 1.0, 0.0, 0.0, 0.0])
    assert not sim.qvel[11:17].any() and sim.forwarded == 1
    assert not sim.qpos[:12].any() and not sim.qpos[19:].any() and not sim.qvel[:11].any() and not sim.qvel[17:].any()
    assert told["pose_before"][:3] == pytest.approx([0.43, -0.03, 1.04]) and told["pose_after"] == pytest.approx(sim.qpos[12:19].tolist())
    assert perturbation.applied == told
    # It is applied once: the object can be carried again.
    sim.carry(0.50, 0.10, 1.04)
    assert perturbation.after_step(inner, 5) is None and sim.forwarded == 1 and sim.qpos[14] == pytest.approx(1.04)


def test_the_offset_moves_where_it_comes_to_stand():
    sim, perturbation = _Sim(), _perturbation(offset_xy=[0.05, -0.02])
    inner = SimpleNamespace(sim=sim)
    perturbation.after_step(inner, 1)
    sim.carry(0.45, 0.0, 1.05)

    perturbation.after_step(inner, 2)

    assert sim.qpos[12:15].tolist() == pytest.approx([0.50, -0.02, 0.90])


def test_a_reset_starts_it_again_from_the_pose_of_the_new_start():
    sim, perturbation = _Sim(), _perturbation()
    inner = SimpleNamespace(sim=sim)
    perturbation.after_step(inner, 1)
    sim.carry(0.45, 0.0, 1.05)
    assert perturbation.after_step(inner, 2) is not None

    perturbation.start_episode()
    sim.carry(0.30, 0.10, 0.90, tilt=0.0)

    assert perturbation.applied is None and perturbation.after_step(inner, 1) is None  # the new start pose
    sim.carry(0.30, 0.10, 1.05)
    assert perturbation.after_step(inner, 2) is None  # lifted, not moved from the new start
    sim.carry(0.35, 0.10, 1.05)
    assert perturbation.after_step(inner, 3)["pose_after"][:3] == pytest.approx([0.35, 0.10, 0.90])


def test_the_pose_it_starts_from_is_the_one_after_the_settle_steps_of_the_reset():
    """On the real simulator a thing comes down onto its surface during the settle steps (5.8 cm, 2026-11-15)."""
    sim, perturbation = _Sim(), _perturbation(lifted_m=0.10, moved_m=0.0)
    perturbation = Perturbation(perturbation.spec, settle_steps=3)
    inner = SimpleNamespace(sim=sim)
    sim.carry(0.40, -0.05, 0.96, tilt=0.0)  # still coming down
    assert perturbation.after_step(inner, 1) is None
    sim.carry(0.40, -0.05, 0.92, tilt=0.0)
    assert perturbation.after_step(inner, 2) is None
    sim.carry(0.40, -0.05, 0.90, tilt=0.0)  # at rest when the program starts
    assert perturbation.after_step(inner, 3) is None and perturbation.applied is None
    sim.carry(0.40, -0.05, 0.99)
    assert perturbation.after_step(inner, 4) is None  # 0.09 above where it stood, not 0.03 above where it was let go
    sim.carry(0.41, -0.05, 1.01)

    told = perturbation.after_step(inner, 5)

    assert told["pose_after"][:3] == pytest.approx([0.41, -0.05, 0.90]) and told["rise_m"] == pytest.approx(0.11)
    for wrong in (-1, 2.0, True):
        with pytest.raises(ValueError):
            Perturbation(perturbation.spec, settle_steps=wrong)


def test_what_fails_in_it_is_told_by_its_type_and_does_not_end_an_episode():
    perturbation = _perturbation(object="another_1")  # no such joint in the scene
    inner = SimpleNamespace(sim=_Sim())

    assert perturbation.after_step(inner, 1) == {"error": "ValueError"}
    assert perturbation.error == "ValueError" and perturbation.applied is None
    assert perturbation.after_step(inner, 2) is None  # and it is not tried again


# --------------------------------------------------------------------------------- through the gate
def test_the_gate_applies_it_after_a_step_and_only_the_hosts_row_tells_of_it():
    sim = _Sim()
    env = FakeNativeEnv(on_step=lambda step: sim.carry(0.40 + 0.02 * step, -0.05, 0.90 + 0.06 * step))
    # The fake environment keeps its own simulator for what a step reads; the free joint of the object is added to it.
    addresses = env.sim.model.get_joint_qpos_addr
    env.sim.model.get_joint_qpos_addr = lambda name: (12, 19) if name == "thing_1_joint0" else addresses(name)
    env.sim.model.get_joint_qvel_addr = sim.model.get_joint_qvel_addr
    env.sim.data.qpos, env.sim.data.qvel = sim.qpos, sim.qvel
    env.sim.forward = sim.forward
    sink = MemoryHostSink()
    lifecycle = EpisodeLifecycle(LifecycleLimits(step_budget=20, native_horizon=20, settle_steps=0, wall_clock_s=None, max_recoveries=0))
    lifecycle.start_episode()
    perturbation = _perturbation()
    gated = GatedNativeEnv(env, camera_names=("agentview", "robot0_eye_in_hand"), sink=sink, lifecycle=lambda: lifecycle, perturbation=perturbation)
    gated.reset()

    returned = [gated.step(HOLD) for _ in range(4)]

    # Step 1 gives the start pose (0.42, .., 0.96); the object is 0.12 above it and 0.04 away after step 3.
    assert [("perturbation" in row) for row in sink.steps] == [False, False, True, False]
    assert sink.steps[2]["perturbation"]["native_step"] == 3 and perturbation.applied["native_step"] == 3
    assert sim.forwarded == 1
    for observation, reward, done, info in returned:
        assert (reward, done, info) == (0.0, False, {}) and "perturbation" not in observation
    # Without one the gate does what it did before.
    plain = GatedNativeEnv(FakeNativeEnv(), camera_names=("agentview", "robot0_eye_in_hand"), sink=MemoryHostSink(), lifecycle=lambda: lifecycle)
    plain.reset()
    plain.step(HOLD)


# ------------------------------------------------------------------------- plans and registered cases
def test_a_situation_can_be_registered_with_a_perturbation_and_its_cases_carry_it(tmp_path):
    host_only = tmp_path / "host_only"
    spec = tmp_path / "slip.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")
    digest = hashlib.sha256(spec.read_bytes()).hexdigest()

    told = skill_round.register_cases(
        host_only,
        "round-5",
        situations={
            "slip": {"variation": "the suite's own scene", "intent": "a recovery branch", "scene": None, "perturbation": str(spec)},
            "plain": {"variation": "the suite's own scene", "intent": "retention", "scene": None},
        },
        cases={"dev-slip": {"situation": "slip", "seed": 1, "group": "development"}, "val-1": {"situation": "plain", "seed": 9, "group": "validation"}},
        by="Agent B",
        note="before any episode of the round",
    )

    assert told["situations"]["slip"]["perturbation"] == str(spec) and told["situations"]["slip"]["perturbation_sha256"] == digest
    assert "perturbation" not in told["situations"]["plain"]
    start = skill_round.case_start(host_only, "round-5", "dev-slip", groups=("development",))["start"]
    assert start == {"seed": 1, "perturbation": spec, "perturbation_sha256": digest, "perturbation_label": "slip"}
    assert skill_round.case_start(host_only, "round-5", "val-1", groups=("validation",))["start"] == {"seed": 9}
    spec.write_text(json.dumps({**SPEC, "kind": "push"}), encoding="utf-8")
    with pytest.raises(ValueError, match="kind"):
        skill_round.register_cases(
            host_only, "round-6", situations={"slip": {"variation": "v", "intent": "i", "scene": None, "perturbation": str(spec)}}, cases={}, by="B", note="n"
        )


def test_a_plan_names_a_perturbation_by_file_digest_and_label_or_names_none(tmp_path):
    plan = libero_episode.plans()["drawer-collection"]
    spec = tmp_path / "slip.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")

    with pytest.raises(ValueError, match="perturbation"):
        dataclasses.replace(plan, perturbation=spec)
    named = dataclasses.replace(plan, perturbation=spec, perturbation_sha256=hashlib.sha256(spec.read_bytes()).hexdigest(), perturbation_label="slip")
    assert named.describe()["perturbation"] == str(spec)
    # The three fields are the host's: one of them in a public row is a leak.
    assert {"perturbation", "perturbation_sha256", "perturbation_label"} <= libero_episode.HOST_ONLY_KEYS
