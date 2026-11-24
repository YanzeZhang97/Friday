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
from friday_agent.perturbation import HAND_BODY, KINDS, Perturbation, PerturbationSpec, load_spec

SPEC = {
    "kind": "carried_object_set_down",
    "object": "thing_1",
    "lifted_m": 0.10,
    "moved_m": 0.03,
    "offset_xy": [0.0, 0.0],
    "note": "a carried thing leaves the hand once and comes to stand below",
}
START = np.array([0.40, -0.05, 0.90, 1.0, 0.0, 0.0, 0.0])
HAND = np.array([0.10, 0.00, 1.20])
HOLD = np.zeros(8)


class _Sim:
    """As much of a simulator as a perturbation touches: the free joint of one object among other entries, and the hand."""

    def __init__(self) -> None:
        self.qpos = np.zeros(20)
        self.qvel = np.zeros(19)
        self.qpos[12:19] = START  # after the entries a fake environment uses for its own joints
        self.qvel[11:17] = 0.5
        self.hand = HAND.copy()
        self.hand_reads = 0
        self.forwarded = 0
        self.model = SimpleNamespace(get_joint_qpos_addr=self._qpos_addr, get_joint_qvel_addr=self._qvel_addr)
        self.data = SimpleNamespace(qpos=self.qpos, qvel=self.qvel, get_body_xpos=self._body_xpos)

    def _qpos_addr(self, name: str):
        if name != "thing_1_joint0":
            raise ValueError(name)
        return (12, 19)

    def _qvel_addr(self, name: str):
        return (11, 17)

    def _body_xpos(self, name: str):
        if name != HAND_BODY:
            raise ValueError(name)
        self.hand_reads += 1
        return self.hand  # the simulator's own entry, as a binding gives it: what is kept of it has to be a copy

    def reach(self, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> None:
        """The hand that far from where this fake starts it."""
        self.hand[:] = HAND + (x, y, z)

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


# ------------------------------- a standing object shifted while the hand is under way (framework 0.14.0)
MOTION = {
    "kind": "standing_object_shifted_in_motion",
    "object": "thing_1",
    "after_hand_travel_m": 0.10,
    "offset_xy": [0.08, 0.0],
    "note": "a standing thing is displaced once while the arm moves toward its work",
}


def _motion(**changes) -> Perturbation:
    return Perturbation(PerturbationSpec.from_mapping({**MOTION, **changes}))


def test_the_third_kind_has_its_own_entries_and_the_other_two_keep_theirs():
    spec = PerturbationSpec.from_mapping(MOTION)

    assert KINDS[:3] == ("carried_object_set_down", "standing_object_shifted", "standing_object_shifted_in_motion") and HAND_BODY == "gripper0_eef"
    assert spec.kind in KINDS and spec.after_hand_travel_m == 0.10 and (spec.at_native_step, spec.lifted_m, spec.moved_m) == (None, None, None)
    assert spec.to_mapping() == MOTION and list(spec.to_mapping()) == ["kind", "object", "after_hand_travel_m", "offset_xy", "note"]
    assert PerturbationSpec.from_mapping({**MOTION, "after_hand_travel_m": 1}).after_hand_travel_m == 1  # a whole number of metres is one
    # The other two are what they were, read from a file or made by position.
    carried, shifted = PerturbationSpec.from_mapping(SPEC), PerturbationSpec.from_mapping(SHIFT)
    assert carried.to_mapping() == SPEC and shifted.to_mapping() == SHIFT and carried.after_hand_travel_m is None and shifted.after_hand_travel_m is None
    assert PerturbationSpec("carried_object_set_down", "thing_1", 0.10, 0.03, (0.0, 0.0), SPEC["note"]) == carried
    assert PerturbationSpec("standing_object_shifted", "thing_1", None, None, (0.08, 0.0), SHIFT["note"], 5) == shifted
    for change in (
        {"after_hand_travel_m": 0},
        {"after_hand_travel_m": 0.0},
        {"after_hand_travel_m": -0.1},
        {"after_hand_travel_m": "0.1"},
        {"after_hand_travel_m": None},
        {"after_hand_travel_m": True},
        {"after_hand_travel_m": float("inf")},
        {"after_hand_travel_m": float("nan")},
        {"object": "../x"},
        {"offset_xy": [0.08]},
        {"note": ""},
    ):
        with pytest.raises(ValueError):
            PerturbationSpec.from_mapping({**MOTION, **change})
    # The entries of one kind are not those of another.
    for mapping in (
        {**MOTION, "at_native_step": 5},
        {**MOTION, "lifted_m": 0.1},
        {key: value for key, value in MOTION.items() if key != "after_hand_travel_m"},
        {**SHIFT, "after_hand_travel_m": 0.1},
        {**SPEC, "after_hand_travel_m": 0.1},
        {**SHIFT, "kind": "standing_object_shifted_in_motion"},
        {**MOTION, "kind": "standing_object_shifted"},
        {**MOTION, "kind": "carried_object_set_down"},
    ):
        with pytest.raises(ValueError, match="exactly"):
            PerturbationSpec.from_mapping(mapping)
    with pytest.raises(ValueError, match="one of"):
        PerturbationSpec.from_mapping({**MOTION, "kind": "push"})
    # Nor is a specification made with the condition of another kind: it is None.
    for change in ({"at_native_step": 5}, {"lifted_m": 0.1}, {"moved_m": 0.03}):
        with pytest.raises(ValueError, match="travel of the hand"):
            dataclasses.replace(spec, **change)
    for other in (carried, shifted):
        with pytest.raises(ValueError, match="travel of the hand"):
            dataclasses.replace(other, after_hand_travel_m=0.1)


def test_a_standing_object_is_shifted_once_when_the_hand_has_travelled_and_keeps_its_height_and_orientation():
    sim, perturbation = _Sim(), _motion()
    inner = SimpleNamespace(sim=sim)
    sim.qpos[15:19] = (np.cos(0.4), 0.0, 0.0, np.sin(0.4))  # turned about the upright axis
    sim.qvel[11:17] = 0.01  # at rest: slower than the reference

    assert perturbation.after_step(inner, 1) is None  # the pose it starts from, and where the hand is then
    for step in range(2, 21):
        assert perturbation.after_step(inner, step) is None  # the hand has not left its start: no step is the one
    sim.reach(x=0.05)
    assert perturbation.after_step(inner, 21) is None
    sim.reach(x=0.06, y=0.06, z=-0.05)  # 0.0985 m in a straight line
    assert perturbation.after_step(inner, 22) is None and sim.forwarded == 0
    sim.reach(x=0.06, y=0.06, z=-0.06)  # 0.1039 m: far enough in three dimensions, 0.085 m along the table

    told = perturbation.after_step(inner, 23)

    assert told is not None and (told["kind"], told["object"], told["native_step"]) == ("standing_object_shifted_in_motion", "thing_1", 23)
    assert set(told) == {"kind", "object", "native_step", "rise_m", "moved_m", "pose_before", "pose_after", "hand_travel_m"}
    assert told["hand_travel_m"] == pytest.approx(np.sqrt(0.0108)) and told["rise_m"] == pytest.approx(0.0) and told["moved_m"] == pytest.approx(0.0)
    # Moved on its surface, with the height and the orientation it had, at rest; nothing else is touched, the hand least of all.
    assert sim.qpos[12:19].tolist() == pytest.approx([0.48, -0.05, 0.90, np.cos(0.4), 0.0, 0.0, np.sin(0.4)])
    assert not sim.qvel[11:17].any() and sim.forwarded == 1
    assert not sim.qpos[:12].any() and not sim.qpos[19:].any() and not sim.qvel[:11].any() and not sim.qvel[17:].any()
    assert sim.hand.tolist() == pytest.approx([0.16, 0.06, 1.14])
    assert told["pose_before"][:3] == pytest.approx([0.40, -0.05, 0.90]) and told["pose_after"] == pytest.approx(sim.qpos[12:19].tolist())
    assert perturbation.applied == told
    sim.reach(x=0.30)
    assert perturbation.after_step(inner, 24) is None and sim.forwarded == 1 and sim.qpos[12] == pytest.approx(0.48)  # once


def test_the_shift_in_motion_waits_while_the_object_is_lifted_or_moving_and_takes_the_pose_it_has_then():
    sim, perturbation = _Sim(), _motion(offset_xy=[0.0, -0.06])
    inner = SimpleNamespace(sim=sim)
    _rest(sim)
    perturbation.after_step(inner, 1)
    sim.reach(z=0.20)  # the hand has travelled
    sim.carry(0.45, 0.10, 1.04)  # with the object in it: lifted and moving

    assert perturbation.after_step(inner, 2) is None and perturbation.after_step(inner, 3) is None and sim.forwarded == 0
    sim.qpos[12:15] = (0.50, 0.20, 0.901)  # set down somewhere else, upright about another axis, still settling
    sim.qpos[15:19] = (np.cos(0.4), 0.0, 0.0, np.sin(0.4))
    sim.qvel[11:17] = 0.2
    assert perturbation.after_step(inner, 4) is None and sim.forwarded == 0
    _rest(sim)
    sim.reach(z=0.05)  # it stands at rest now, and the hand is back near its start: both hold at one step, or it waits
    assert perturbation.after_step(inner, 5) is None and sim.forwarded == 0
    sim.reach(x=-0.12)

    told = perturbation.after_step(inner, 6)

    # From where it stands now, with the height and the orientation it has now.
    assert told is not None and told["native_step"] == 6 and told["hand_travel_m"] == pytest.approx(0.12)
    assert sim.qpos[12:19].tolist() == pytest.approx([0.50, 0.14, 0.901, np.cos(0.4), 0.0, 0.0, np.sin(0.4)])


def test_a_reset_reads_where_the_hand_starts_again():
    sim, perturbation = _Sim(), _motion()
    inner = SimpleNamespace(sim=sim)
    _rest(sim)
    perturbation.after_step(inner, 1)
    sim.reach(x=0.15)
    assert perturbation.after_step(inner, 2)["hand_travel_m"] == pytest.approx(0.15)

    perturbation.start_episode()
    sim.carry(0.30, 0.10, 0.90, tilt=0.0)
    _rest(sim)

    # The new episode starts with the hand where the last one left it: from there nothing has travelled yet.
    assert perturbation.applied is None and perturbation.after_step(inner, 1) is None
    assert perturbation.after_step(inner, 2) is None and sim.forwarded == 1
    sim.reach(x=0.08)  # 0.07 m from the new start
    assert perturbation.after_step(inner, 3) is None
    sim.reach(x=0.04)  # 0.11 m from the new start, 0.04 m from the old one

    told = perturbation.after_step(inner, 4)

    assert told["hand_travel_m"] == pytest.approx(0.11) and told["pose_after"][:3] == pytest.approx([0.38, 0.10, 0.90])


def test_where_the_hand_starts_is_read_at_the_step_that_ends_the_settle_steps_of_the_reset():
    sim = _Sim()
    perturbation = Perturbation(PerturbationSpec.from_mapping(MOTION), settle_steps=3)
    inner = SimpleNamespace(sim=sim)
    _rest(sim)
    sim.reach(z=0.30)  # the arm still comes to where it starts
    assert perturbation.after_step(inner, 1) is None
    sim.reach(z=0.12)
    assert perturbation.after_step(inner, 2) is None and sim.hand_reads == 0
    sim.reach()
    assert perturbation.after_step(inner, 3) is None and sim.hand_reads == 1  # the state the program starts in
    sim.reach(z=0.09)
    assert perturbation.after_step(inner, 4) is None  # 0.09 m from where the program found it, not 0.21 m from step 1
    sim.reach(z=0.11)

    assert perturbation.after_step(inner, 5)["hand_travel_m"] == pytest.approx(0.11)


def test_the_first_two_kinds_never_read_the_hand_and_the_third_fails_without_it():
    for perturbation, carried in ((_perturbation(), True), (_shift(at_native_step=2), False)):
        counted, silent = _Sim(), _Sim()
        del silent.data.get_body_xpos  # a simulator, or a test double, that tells nothing of the hand
        for sim in (counted, silent):
            perturbation.start_episode()
            inner = SimpleNamespace(sim=sim)
            _rest(sim)
            assert perturbation.after_step(inner, 1) is None
            if carried:
                sim.carry(0.45, 0.0, 1.05)

            told = perturbation.after_step(inner, 2)

            assert told is not None and "error" not in told and "hand_travel_m" not in told and perturbation.error is None
            assert set(told) == {"kind", "object", "native_step", "rise_m", "moved_m", "pose_before", "pose_after"}
        assert counted.hand_reads == 0
    # The third kind reads it at the start and at every step after; what fails there is told by its type like anything else.
    sim, perturbation = _Sim(), _motion()
    for step in (1, 2, 3):
        assert perturbation.after_step(SimpleNamespace(sim=sim), step) is None
    assert sim.hand_reads == 3
    sim, perturbation = _Sim(), _motion()
    del sim.data.get_body_xpos
    assert perturbation.after_step(SimpleNamespace(sim=sim), 1) == {"error": "AttributeError"}
    assert perturbation.applied is None and perturbation.after_step(SimpleNamespace(sim=sim), 2) is None
    sim, perturbation = _Sim(), _motion()
    sim.data.get_body_xpos = lambda name: np.zeros(2)  # not a position
    assert perturbation.after_step(SimpleNamespace(sim=sim), 1) == {"error": "ValueError"} and perturbation.applied is None


# ------------------------ a standing object shifted when the hand comes within reach of a thing (framework 0.15.0)
APPROACH = {
    "kind": "standing_object_shifted_on_approach",
    "object": "thing_1",
    "approached": "thing_1",
    "within_m": 0.20,
    "offset_xy": [0.08, 0.0],
    "note": "a standing thing is displaced once as the hand comes down on it",
}


class _PairSim(_Sim):
    """The same, with a second thing that has a free joint of its own: 0.30 m to the side of the hand's start and 0.30 m below it."""

    def __init__(self) -> None:
        super().__init__()
        self.qpos[0:7] = (0.10, 0.30, 0.90, 1.0, 0.0, 0.0, 0.0)

    def _qpos_addr(self, name: str):
        return (0, 7) if name == "thing_2_joint0" else super()._qpos_addr(name)

    def _qvel_addr(self, name: str):
        return (0, 6) if name == "thing_2_joint0" else super()._qvel_addr(name)


def _approach(**changes) -> Perturbation:
    return Perturbation(PerturbationSpec.from_mapping({**APPROACH, **changes}))


def test_the_fourth_kind_has_its_own_entries_and_the_other_three_keep_theirs():
    spec = PerturbationSpec.from_mapping(APPROACH)

    # The first four kinds (a fifth came with framework 0.21.0: test_the_fifth_kind_has_its_own_entries_and_the_other_four_keep_theirs).
    assert KINDS[:4] == ("carried_object_set_down", "standing_object_shifted", "standing_object_shifted_in_motion", "standing_object_shifted_on_approach")
    assert (spec.approached, spec.within_m) == ("thing_1", 0.20)
    assert (spec.at_native_step, spec.lifted_m, spec.moved_m, spec.after_hand_travel_m) == (None, None, None, None)
    assert spec.to_mapping() == APPROACH and list(spec.to_mapping()) == ["kind", "object", "approached", "within_m", "offset_xy", "note"]
    assert PerturbationSpec.from_mapping({**APPROACH, "approached": "thing_2", "within_m": 1}).approached == "thing_2"  # another thing; a whole metre
    # The other three are what they were, and none of them names a thing the hand comes near.
    carried, shifted, moving = (PerturbationSpec.from_mapping(mapping) for mapping in (SPEC, SHIFT, MOTION))
    assert (carried.to_mapping(), shifted.to_mapping(), moving.to_mapping()) == (SPEC, SHIFT, MOTION)
    assert all((other.approached, other.within_m) == (None, None) for other in (carried, shifted, moving))
    assert PerturbationSpec("standing_object_shifted_in_motion", "thing_1", None, None, (0.08, 0.0), MOTION["note"], None, 0.10) == moving
    for change in (
        {"within_m": 0},
        {"within_m": -0.1},
        {"within_m": "0.2"},
        {"within_m": None},
        {"within_m": True},
        {"within_m": float("inf")},
        {"within_m": float("nan")},
        {"approached": "../x"},
        {"approached": ""},
        {"approached": None},
        {"approached": 5},
        {"object": "../x"},
        {"offset_xy": [0.08]},
        {"note": ""},
    ):
        with pytest.raises(ValueError):
            PerturbationSpec.from_mapping({**APPROACH, **change})
    # The entries of one kind are not those of another.
    for mapping in (
        {**APPROACH, "at_native_step": 5},
        {**APPROACH, "after_hand_travel_m": 0.1},
        {**APPROACH, "lifted_m": 0.1},
        {key: value for key, value in APPROACH.items() if key != "approached"},
        {key: value for key, value in APPROACH.items() if key != "within_m"},
        {**MOTION, "within_m": 0.2},
        {**SHIFT, "approached": "thing_1"},
        {**SPEC, "approached": "thing_1", "within_m": 0.2},
        {**APPROACH, "kind": "standing_object_shifted_in_motion"},
        {**MOTION, "kind": "standing_object_shifted_on_approach"},
    ):
        with pytest.raises(ValueError, match="exactly"):
            PerturbationSpec.from_mapping(mapping)
    # Nor is a specification made with the condition of another kind: it is None.
    for change in ({"at_native_step": 5}, {"lifted_m": 0.1}, {"moved_m": 0.03}, {"after_hand_travel_m": 0.1}):
        with pytest.raises(ValueError, match="comes near"):
            dataclasses.replace(spec, **change)
    for other in (carried, shifted, moving):
        for change in ({"approached": "thing_1"}, {"within_m": 0.2}):
            with pytest.raises(ValueError, match="comes near"):
                dataclasses.replace(other, **change)


def test_a_standing_object_is_shifted_once_when_the_hand_comes_within_reach_of_it_and_keeps_its_height_and_orientation():
    sim, perturbation = _Sim(), _approach()
    inner = SimpleNamespace(sim=sim)
    sim.qpos[15:19] = (np.cos(0.4), 0.0, 0.0, np.sin(0.4))  # turned about the upright axis
    sim.qvel[11:17] = 0.01  # at rest: slower than the reference

    assert perturbation.after_step(inner, 1) is None  # the pose it starts from; the hand is 0.43 m from the thing
    for step in range(2, 6):
        assert perturbation.after_step(inner, step) is None  # however long the hand stays away, no step is the one
    sim.reach(x=0.30, y=-0.05, z=0.30)  # straight above the thing, 0.60 m from it: far on its way, and not near
    assert perturbation.after_step(inner, 6) is None
    sim.reach(x=0.30, y=-0.05, z=-0.09)  # 0.21 m above it
    assert perturbation.after_step(inner, 7) is None and sim.forwarded == 0
    sim.reach(x=0.30, y=-0.05, z=-0.11)  # 0.19 m above it: within reach

    told = perturbation.after_step(inner, 8)

    assert told is not None and (told["kind"], told["object"], told["native_step"]) == ("standing_object_shifted_on_approach", "thing_1", 8)
    assert set(told) == {"kind", "object", "native_step", "rise_m", "moved_m", "pose_before", "pose_after", "approached", "hand_distance_m"}
    assert told["approached"] == "thing_1" and told["hand_distance_m"] == pytest.approx(0.19)
    # Moved on its surface, with the height and the orientation it had, at rest; nothing else is touched, the hand least of all.
    assert sim.qpos[12:19].tolist() == pytest.approx([0.48, -0.05, 0.90, np.cos(0.4), 0.0, 0.0, np.sin(0.4)])
    assert not sim.qvel[11:17].any() and sim.forwarded == 1
    assert not sim.qpos[:12].any() and not sim.qpos[19:].any() and not sim.qvel[:11].any() and not sim.qvel[17:].any()
    assert sim.hand.tolist() == pytest.approx([0.40, -0.05, 1.09])
    assert told["pose_before"][:3] == pytest.approx([0.40, -0.05, 0.90]) and told["pose_after"] == pytest.approx(sim.qpos[12:19].tolist())
    assert perturbation.applied == told
    sim.reach(x=0.38, y=-0.05, z=-0.15)  # the hand comes down on where it stands now
    assert perturbation.after_step(inner, 9) is None and sim.forwarded == 1 and sim.qpos[12] == pytest.approx(0.48)  # once


def test_another_thing_is_shifted_when_the_hand_comes_within_reach_of_the_approached_one():
    sim, perturbation = _PairSim(), _approach(approached="thing_2", offset_xy=[0.0, -0.06])
    inner = SimpleNamespace(sim=sim)
    _rest(sim)
    second = sim.qpos[0:7].copy()

    assert perturbation.after_step(inner, 1) is None
    sim.reach(x=0.30, y=-0.05, z=-0.20)  # 0.10 m above the thing that will be moved, 0.47 m from the approached one
    assert perturbation.after_step(inner, 2) is None and sim.forwarded == 0
    sim.reach(y=0.30, z=-0.09)  # 0.21 m above the approached one
    assert perturbation.after_step(inner, 3) is None
    sim.reach(y=0.30, z=-0.11)

    told = perturbation.after_step(inner, 4)

    assert (told["object"], told["approached"], told["native_step"]) == ("thing_1", "thing_2", 4) and told["hand_distance_m"] == pytest.approx(0.19)
    assert sim.qpos[12:15].tolist() == pytest.approx([0.40, -0.11, 0.90]) and told["pose_before"][:3] == pytest.approx([0.40, -0.05, 0.90])
    assert sim.qpos[0:7].tolist() == second.tolist() and sim.forwarded == 1  # the approached thing stays where it stands


def test_the_shift_on_approach_waits_while_the_object_is_lifted_or_moving_and_takes_the_pose_it_has_then():
    sim, perturbation = _Sim(), _approach(offset_xy=[0.0, -0.06])
    inner = SimpleNamespace(sim=sim)
    _rest(sim)
    perturbation.after_step(inner, 1)
    sim.carry(0.45, 0.10, 1.04)  # in the hand: lifted and moving
    sim.hand[:] = (0.45, 0.10, 1.14)  # 0.10 m from it

    assert perturbation.after_step(inner, 2) is None and perturbation.after_step(inner, 3) is None and sim.forwarded == 0
    sim.qpos[12:15] = (0.50, 0.20, 0.901)  # set down somewhere else, upright about another axis, still settling
    sim.qpos[15:19] = (np.cos(0.4), 0.0, 0.0, np.sin(0.4))
    sim.qvel[11:17] = 0.2
    sim.hand[:] = (0.50, 0.20, 1.05)
    assert perturbation.after_step(inner, 4) is None and sim.forwarded == 0
    _rest(sim)
    sim.hand[:] = (0.50, 0.20, 1.20)  # it stands at rest now, and the hand has gone 0.30 m up: both hold at one step, or it waits
    assert perturbation.after_step(inner, 5) is None and sim.forwarded == 0
    sim.hand[:] = (0.50, 0.20, 1.08)

    told = perturbation.after_step(inner, 6)

    # From where it stands now, with the height and the orientation it has now.
    assert told is not None and told["native_step"] == 6 and told["hand_distance_m"] == pytest.approx(0.179)
    assert sim.qpos[12:19].tolist() == pytest.approx([0.50, 0.14, 0.901, np.cos(0.4), 0.0, 0.0, np.sin(0.4)])


def test_the_fourth_kind_reads_the_hand_at_every_step_after_the_start_and_fails_without_it_or_without_the_approached_thing():
    sim, perturbation = _Sim(), _approach()
    for step in (1, 2, 3):
        assert perturbation.after_step(SimpleNamespace(sim=sim), step) is None
    assert sim.hand_reads == 2  # where the hand starts is nothing to this kind: it is read from the step after the start
    sim, perturbation = _Sim(), _approach()
    del sim.data.get_body_xpos
    assert perturbation.after_step(SimpleNamespace(sim=sim), 1) is None
    assert perturbation.after_step(SimpleNamespace(sim=sim), 2) == {"error": "AttributeError"}
    assert perturbation.applied is None and perturbation.after_step(SimpleNamespace(sim=sim), 3) is None
    sim, perturbation = _Sim(), _approach(approached="thing_9")  # a thing the scene does not have
    assert perturbation.after_step(SimpleNamespace(sim=sim), 1) is None
    assert perturbation.after_step(SimpleNamespace(sim=sim), 2) == {"error": "ValueError"} and perturbation.applied is None


def test_a_shift_on_approach_is_registered_with_a_situation_like_the_other_kinds(tmp_path):
    file = tmp_path / "approach.json"
    file.write_text(json.dumps(APPROACH), encoding="utf-8")

    told = skill_round.register_cases(
        tmp_path,
        "round-y",
        situations={"late": {"variation": "v", "intent": "i", "scene": None, "perturbation": str(file)}},
        cases={"p-1": {"situation": "late", "seed": 3, "group": "validation"}},
        by="operator",
        note="n",
    )

    assert told["situations"]["late"]["perturbation_sha256"] == hashlib.sha256(file.read_bytes()).hexdigest()
    start = skill_round.case_start(tmp_path, "round-y", "p-1", groups=("validation",))["start"]
    assert load_spec(start["perturbation"]).within_m == 0.20 and load_spec(start["perturbation"]).approached == "thing_1"



# ------------------------------------------------------- the fifth kind: a thing moved after another was taken up (0.21.0)
# The user's instruction of 2026-11-21, 20:23 CST (PROJECT.md D62), item 4: "The chosen destination becomes occupied after
# pickup". The condition is on the thing the hand takes up: once it has risen, a standing thing is moved.
AFTER_LIFT = {
    "kind": "standing_object_shifted_after_lift",
    "object": "thing_1",
    "lifted": "thing_2",
    "lifted_m": 0.05,
    "offset_xy": [0.08, 0.0],
    "also": [],
    "note": "a standing thing is moved once, after the hand has taken up another",
}


def _after_lift(**changes) -> Perturbation:
    return Perturbation(PerturbationSpec.from_mapping({**AFTER_LIFT, **changes}))


def test_the_fifth_kind_has_its_own_entries_and_the_other_four_keep_theirs():
    spec = PerturbationSpec.from_mapping(AFTER_LIFT)

    assert KINDS[:5] == (
        "carried_object_set_down",
        "standing_object_shifted",
        "standing_object_shifted_in_motion",
        "standing_object_shifted_on_approach",
        "standing_object_shifted_after_lift",
    )
    assert (spec.lifted, spec.lifted_m) == ("thing_2", 0.05)
    assert (spec.at_native_step, spec.moved_m, spec.after_hand_travel_m, spec.approached, spec.within_m) == (None, None, None, None, None)
    assert spec.to_mapping() == AFTER_LIFT and list(spec.to_mapping()) == ["kind", "object", "lifted", "lifted_m", "offset_xy", "also", "note"]
    assert spec.also == ()
    two = PerturbationSpec.from_mapping({**AFTER_LIFT, "also": [{"object": "thing_3", "offset_xy": [0.0, 0.1]}]})
    assert two.also == (("thing_3", (0.0, 0.1)),) and two.to_mapping()["also"] == [{"object": "thing_3", "offset_xy": [0.0, 0.1]}]
    others = [PerturbationSpec.from_mapping(mapping) for mapping in (SPEC, SHIFT, MOTION, APPROACH)]
    assert [other.to_mapping() for other in others] == [SPEC, SHIFT, MOTION, APPROACH] and all(other.lifted is None for other in others)
    for change in (
        {"lifted_m": 0},
        {"lifted_m": -0.1},
        {"lifted_m": "0.05"},
        {"lifted_m": None},
        {"lifted_m": True},
        {"lifted_m": float("nan")},
        {"lifted": "thing_1"},  # the thing that is moved stands: it is not the one taken up
        {"also": [{"object": "thing_2", "offset_xy": [0.0, 0.1]}]},  # nor is any other thing that is moved
        {"also": [{"object": "thing_1", "offset_xy": [0.0, 0.1]}]},  # a thing is moved once
        {"also": [{"object": "thing_3", "offset_xy": [0.0]}]},
        {"also": [{"object": "thing_3"}]},
        {"also": [{"object": "../x", "offset_xy": [0.0, 0.1]}]},
        {"also": [{"object": f"thing_{n}", "offset_xy": [0.0, 0.1]} for n in range(3, 7)]},  # at most three more
        {"also": None},
        {"also": "thing_3"},
        {"lifted": "../x"},
        {"lifted": ""},
        {"lifted": None},
        {"object": "../x"},
        {"offset_xy": [0.08]},
        {"note": ""},
    ):
        with pytest.raises(ValueError):
            PerturbationSpec.from_mapping({**AFTER_LIFT, **change})
    for mapping in (
        {**AFTER_LIFT, "moved_m": 0.03},
        {**AFTER_LIFT, "within_m": 0.2},
        {key: value for key, value in AFTER_LIFT.items() if key != "lifted"},
        {**APPROACH, "lifted": "thing_2"},
        {**SPEC, "lifted": "thing_2"},
        {**AFTER_LIFT, "kind": "standing_object_shifted_on_approach"},
    ):
        with pytest.raises(ValueError, match="exactly"):
            PerturbationSpec.from_mapping(mapping)
    for change in ({"at_native_step": 5}, {"moved_m": 0.03}, {"after_hand_travel_m": 0.1}, {"approached": "thing_2"}, {"within_m": 0.2}):
        with pytest.raises(ValueError, match="taken up"):
            dataclasses.replace(spec, **change)
    for other in others[1:]:
        with pytest.raises(ValueError, match="taken up"):
            dataclasses.replace(other, lifted="thing_2")
        with pytest.raises(ValueError, match="taken up"):
            dataclasses.replace(other, also=(("thing_3", (0.0, 0.1)),))


def test_a_standing_object_is_moved_once_after_another_thing_has_been_taken_up_and_keeps_its_height_and_orientation():
    sim, perturbation = _PairSim(), _after_lift()
    inner = SimpleNamespace(sim=sim)
    sim.qpos[15:19] = (np.cos(0.4), 0.0, 0.0, np.sin(0.4))  # turned about the upright axis
    sim.qvel[11:17] = 0.01  # at rest
    taken = sim.qpos[0:7].copy()

    assert perturbation.after_step(inner, 1) is None  # where both stand when the program starts
    for step in range(2, 5):
        assert perturbation.after_step(inner, step) is None  # nothing is taken up: no step is the one
    sim.qpos[2] = taken[2] + 0.04  # the other thing 4 cm up: not yet
    assert perturbation.after_step(inner, 5) is None and sim.forwarded == 0
    sim.qpos[0:3] = (taken[0] + 0.02, taken[1], taken[2] + 0.06)  # 6 cm up, in the hand

    told = perturbation.after_step(inner, 6)

    assert told is not None and (told["kind"], told["object"], told["native_step"]) == ("standing_object_shifted_after_lift", "thing_1", 6)
    assert set(told) == {"kind", "object", "native_step", "rise_m", "moved_m", "pose_before", "pose_after", "lifted", "lifted_rise_m", "also"}
    assert told["lifted"] == "thing_2" and told["lifted_rise_m"] == pytest.approx(0.06) and told["also"] == []
    assert sim.qpos[12:19].tolist() == pytest.approx([0.48, -0.05, 0.90, np.cos(0.4), 0.0, 0.0, np.sin(0.4)])
    assert not sim.qvel[11:17].any() and sim.forwarded == 1
    assert sim.qpos[0:3].tolist() == pytest.approx([taken[0] + 0.02, taken[1], taken[2] + 0.06])  # the thing in the hand is not touched
    assert perturbation.applied == told
    sim.qpos[2] = taken[2] + 0.20
    assert perturbation.after_step(inner, 7) is None and sim.forwarded == 1  # once


def test_the_shift_after_a_lift_waits_while_the_object_is_lifted_or_moving_and_fails_without_the_lifted_thing():
    sim, perturbation = _PairSim(), _after_lift(offset_xy=[0.0, -0.06])
    inner = SimpleNamespace(sim=sim)
    _rest(sim)
    taken = sim.qpos[0:7].copy()
    perturbation.after_step(inner, 1)
    sim.qpos[2] = taken[2] + 0.10  # the other thing is up
    sim.carry(0.45, 0.10, 1.04)  # and the one to be moved is in motion as well
    assert perturbation.after_step(inner, 2) is None and sim.forwarded == 0
    sim.qpos[12:15] = (0.50, 0.20, 0.901)
    sim.qpos[15:19] = (np.cos(0.4), 0.0, 0.0, np.sin(0.4))
    _rest(sim)

    told = perturbation.after_step(inner, 3)

    assert told is not None and told["native_step"] == 3
    assert sim.qpos[12:19].tolist() == pytest.approx([0.50, 0.14, 0.901, np.cos(0.4), 0.0, 0.0, np.sin(0.4)])
    sim, perturbation = _Sim(), _after_lift(lifted="thing_9")  # a thing the scene does not have
    assert perturbation.after_step(SimpleNamespace(sim=sim), 1) == {"error": "ValueError"} and perturbation.applied is None


def test_more_than_one_standing_thing_is_moved_at_the_same_step_once_all_stand_at_rest():
    sim, perturbation = _PairSim(), _after_lift(also=[{"object": "thing_2", "offset_xy": [0.0, 0.1]}], lifted="thing_9")
    assert perturbation.after_step(SimpleNamespace(sim=sim), 1) == {"error": "ValueError"}  # a thing the scene does not have

    class Trio(_PairSim):
        def __init__(self) -> None:
            super().__init__()
            self.qpos = np.zeros(27)
            self.qvel = np.zeros(25)
            self.qpos[12:19] = START
            self.qpos[0:7] = (0.10, 0.30, 0.90, 1.0, 0.0, 0.0, 0.0)  # thing_2, the one taken up
            self.qpos[20:27] = (0.20, -0.30, 0.90, 1.0, 0.0, 0.0, 0.0)  # thing_3
            self.data = SimpleNamespace(qpos=self.qpos, qvel=self.qvel, get_body_xpos=self._body_xpos)

        def _qpos_addr(self, name: str):
            return (20, 27) if name == "thing_3_joint0" else super()._qpos_addr(name)

        def _qvel_addr(self, name: str):
            return (19, 25) if name == "thing_3_joint0" else super()._qvel_addr(name)

    sim = Trio()
    perturbation = _after_lift(also=[{"object": "thing_3", "offset_xy": [0.05, 0.10]}])
    inner = SimpleNamespace(sim=sim)
    assert perturbation.after_step(inner, 1) is None
    sim.qpos[2] = 0.90 + 0.06  # thing_2 is taken up
    sim.qvel[19:22] = 0.3  # but thing_3 is moving: nothing is moved yet
    assert perturbation.after_step(inner, 2) is None and sim.forwarded == 0
    sim.qvel[19:25] = 0.0

    told = perturbation.after_step(inner, 3)

    assert told is not None and told["native_step"] == 3 and told["object"] == "thing_1"
    assert sim.qpos[12:15].tolist() == pytest.approx([0.48, -0.05, 0.90]) and sim.qpos[20:23].tolist() == pytest.approx([0.25, -0.20, 0.90])
    assert [entry["object"] for entry in told["also"]] == ["thing_3"]
    assert told["also"][0]["pose_before"][:3] == pytest.approx([0.20, -0.30, 0.90]) and told["also"][0]["pose_after"][:3] == pytest.approx([0.25, -0.20, 0.90])
    assert not sim.qvel[11:17].any() and not sim.qvel[19:25].any() and sim.forwarded == 1
    assert perturbation.after_step(inner, 4) is None and sim.forwarded == 1  # once


def test_a_shift_after_a_lift_is_registered_with_a_situation_like_the_other_kinds(tmp_path):
    file = tmp_path / "after-lift.json"
    file.write_text(json.dumps(AFTER_LIFT), encoding="utf-8")

    told = skill_round.register_cases(
        tmp_path,
        "round-z",
        situations={"taken": {"variation": "v", "intent": "i", "scene": None, "perturbation": str(file)}},
        cases={"p-1": {"situation": "taken", "seed": 3, "group": "validation"}},
        by="operator",
        note="n",
    )

    assert told["situations"]["taken"]["perturbation_sha256"] == hashlib.sha256(file.read_bytes()).hexdigest()
    start = skill_round.case_start(tmp_path, "round-z", "p-1", groups=("validation",))["start"]
    assert load_spec(start["perturbation"]).lifted == "thing_2" and load_spec(start["perturbation"]).lifted_m == 0.05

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
