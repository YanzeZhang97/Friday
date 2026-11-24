"""A registered change that moves several standing things at once while the hand is under way (framework 0.26.0).

``standing_object_shifted_in_motion`` moves one thing when the hand has travelled a registered distance from where
it started; ``standing_object_shifted_after_lift`` can move up to three more things at its step. The sixth kind,
``standing_objects_shifted_in_motion``, is the first with the ``also`` of the second: a registration can make a
region occupied while a thing is being carried. Host-only; a file of an earlier kind is what it was.
"""

from __future__ import annotations

import hashlib
import json
from types import SimpleNamespace

import numpy as np
import pytest
from test_perturbation import AFTER_LIFT, APPROACH, HAND, MOTION, SHIFT, SPEC, START, _PairSim

from friday_agent import skill_round
from friday_agent.disturbance import host_changes_of
from friday_agent.perturbation import ALSO_KINDS, IN_MOTION_KINDS, KINDS, MAX_ALSO, Perturbation, PerturbationSpec, load_spec

SEVERAL = {
    "kind": "standing_objects_shifted_in_motion",
    "object": "thing_1",
    "after_hand_travel_m": 0.10,
    "offset_xy": [0.08, 0.0],
    "also": [{"object": "thing_2", "offset_xy": [0.0, -0.10]}, {"object": "thing_3", "offset_xy": [0.05, 0.10]}],
    "note": "three standing things are moved at one step while the arm carries another thing to its place",
}


class _Trio(_PairSim):
    """Three things with free joints: thing_1 (the stand-in's own), thing_2 and thing_3, all standing at 0.90 m."""

    def __init__(self) -> None:
        super().__init__()
        self.qpos = np.zeros(27)
        self.qvel = np.zeros(25)
        self.qpos[12:19] = START
        self.qpos[0:7] = (0.10, 0.30, 0.90, 1.0, 0.0, 0.0, 0.0)  # thing_2
        self.qpos[20:27] = (0.20, -0.30, 0.90, 1.0, 0.0, 0.0, 0.0)  # thing_3
        self.data = SimpleNamespace(qpos=self.qpos, qvel=self.qvel, get_body_xpos=self._body_xpos)

    def _qpos_addr(self, name: str):
        return (20, 27) if name == "thing_3_joint0" else super()._qpos_addr(name)

    def _qvel_addr(self, name: str):
        return (19, 25) if name == "thing_3_joint0" else super()._qvel_addr(name)


def _several(**changes) -> Perturbation:
    return Perturbation(PerturbationSpec.from_mapping({**SEVERAL, **changes}))


def test_the_sixth_kind_has_its_own_entries_and_the_other_five_keep_theirs():
    spec = PerturbationSpec.from_mapping(SEVERAL)

    assert KINDS[5:] == ("standing_objects_shifted_in_motion",) and len(KINDS) == 6
    assert IN_MOTION_KINDS == ("standing_object_shifted_in_motion", "standing_objects_shifted_in_motion")
    assert ALSO_KINDS == ("standing_object_shifted_after_lift", "standing_objects_shifted_in_motion") and MAX_ALSO == 3
    assert spec.after_hand_travel_m == 0.10 and spec.also == (("thing_2", (0.0, -0.10)), ("thing_3", (0.05, 0.10)))
    assert (spec.at_native_step, spec.lifted, spec.lifted_m, spec.moved_m, spec.approached, spec.within_m) == (None,) * 6
    assert spec.to_mapping() == SEVERAL and list(spec.to_mapping()) == ["kind", "object", "after_hand_travel_m", "offset_xy", "also", "note"]
    # The earlier kinds read and write the entries they had: a file of the third kind has no `also` and may not have one.
    for mapping in (SPEC, SHIFT, MOTION, APPROACH, AFTER_LIFT):
        assert PerturbationSpec.from_mapping(mapping).to_mapping() == mapping
    assert PerturbationSpec.from_mapping(MOTION).also == () and "also" not in PerturbationSpec.from_mapping(MOTION).to_mapping()
    with pytest.raises(ValueError, match="exactly: kind, object, after_hand_travel_m, offset_xy, note"):
        PerturbationSpec.from_mapping({**MOTION, "also": []})
    with pytest.raises(ValueError, match="exactly: kind, object, after_hand_travel_m, offset_xy, also, note"):
        PerturbationSpec.from_mapping({key: value for key, value in SEVERAL.items() if key != "also"})


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"after_hand_travel_m": 0}, "greater than 0"),
        ({"after_hand_travel_m": "far"}, "greater than 0"),
        ({"also": [{"object": "thing_1", "offset_xy": [0.0, 0.1]}]}, "moved once"),
        ({"also": [{"object": "thing_2", "offset_xy": [0.0, 0.1]}, {"object": "thing_2", "offset_xy": [0.1, 0.0]}]}, "moved once"),
        ({"also": [{"object": f"thing_{n}", "offset_xy": [0.0, 0.1]} for n in (2, 3, 4, 5)]}, "at most 3"),
        ({"also": [{"object": "thing 2", "offset_xy": [0.0, 0.1]}]}, "letters, digits"),
        ({"also": [{"object": "thing_2", "offset_xy": [0.0]}]}, "two numbers"),
        ({"also": [{"object": "thing_2"}]}, "exactly: object, offset_xy"),
        ({"also": "thing_2"}, "list of things"),
        ({"note": " "}, "what it is for"),
    ],
)
def test_a_file_of_the_sixth_kind_is_refused_when_it_is_not_one(changes, message):
    with pytest.raises(ValueError, match=message):
        PerturbationSpec.from_mapping({**SEVERAL, **changes})


def test_the_sixth_kind_names_no_thing_taken_up_and_no_step():
    spec = PerturbationSpec.from_mapping(SEVERAL)
    for field, value in (("lifted", "thing_9"), ("at_native_step", 5), ("lifted_m", 0.05), ("moved_m", 0.03), ("approached", "thing_2"), ("within_m", 0.1)):
        with pytest.raises(ValueError):
            PerturbationSpec(**{**{f.name: getattr(spec, f.name) for f in spec.__dataclass_fields__.values()}, field: value})


def test_several_standing_things_are_moved_at_one_step_when_the_hand_has_travelled():
    sim, perturbation = _Trio(), _several()
    inner = SimpleNamespace(sim=sim)

    assert perturbation.after_step(inner, 1) is None  # where the three stand and where the hand is when the program starts
    for step in range(2, 6):
        assert perturbation.after_step(inner, step) is None  # the hand has not left its start
    sim.reach(x=0.09)
    assert perturbation.after_step(inner, 6) is None and sim.forwarded == 0
    sim.reach(x=0.06, y=0.06, z=-0.06)  # 0.1039 m in a straight line

    told = perturbation.after_step(inner, 7)

    assert told is not None and (told["kind"], told["object"], told["native_step"]) == ("standing_objects_shifted_in_motion", "thing_1", 7)
    assert set(told) == {"kind", "object", "native_step", "rise_m", "moved_m", "pose_before", "pose_after", "hand_travel_m", "also"}
    assert told["hand_travel_m"] == pytest.approx(np.sqrt(0.0108))
    assert sim.qpos[12:15].tolist() == pytest.approx([0.48, -0.05, 0.90])  # thing_1 by its offset
    assert sim.qpos[0:3].tolist() == pytest.approx([0.10, 0.20, 0.90])  # thing_2 by its own
    assert sim.qpos[20:23].tolist() == pytest.approx([0.25, -0.20, 0.90])  # thing_3 by its own
    assert [entry["object"] for entry in told["also"]] == ["thing_2", "thing_3"]
    assert told["also"][0]["pose_before"][:3] == pytest.approx([0.10, 0.30, 0.90]) and told["also"][0]["pose_after"][:3] == pytest.approx([0.10, 0.20, 0.90])
    assert told["also"][1]["pose_before"][:3] == pytest.approx([0.20, -0.30, 0.90]) and told["also"][1]["pose_after"][:3] == pytest.approx([0.25, -0.20, 0.90])
    assert not sim.qvel[0:6].any() and not sim.qvel[11:17].any() and not sim.qvel[19:25].any() and sim.forwarded == 1
    assert sim.hand.tolist() == pytest.approx((HAND + (0.06, 0.06, -0.06)).tolist())  # the hand is not touched
    assert perturbation.applied == told
    sim.reach(x=0.30)
    assert perturbation.after_step(inner, 8) is None and sim.forwarded == 1  # once


def test_the_change_waits_until_every_thing_it_moves_stands_at_rest():
    sim, perturbation = _Trio(), _several()
    inner = SimpleNamespace(sim=sim)
    assert perturbation.after_step(inner, 1) is None
    sim.reach(x=0.20)
    sim.qvel[19:22] = 0.3  # thing_3 is moving
    assert perturbation.after_step(inner, 2) is None and sim.forwarded == 0
    sim.qvel[19:25] = 0.0
    sim.qpos[2] = 0.90 + 0.05  # thing_2 is off the surface it stood on
    assert perturbation.after_step(inner, 3) is None and sim.forwarded == 0
    sim.qpos[2] = 0.90
    sim.qvel[11:14] = 0.3  # the named object itself is moving
    assert perturbation.after_step(inner, 4) is None and sim.forwarded == 0
    sim.qvel[11:17] = 0.0

    told = perturbation.after_step(inner, 5)

    assert told is not None and told["native_step"] == 5 and len(told["also"]) == 2 and sim.forwarded == 1


def test_without_more_things_the_sixth_kind_moves_one_thing_as_the_third_does():
    sim, perturbation = _Trio(), _several(also=[])
    inner = SimpleNamespace(sim=sim)
    assert perturbation.after_step(inner, 1) is None
    sim.reach(x=0.20)

    told = perturbation.after_step(inner, 2)

    assert told is not None and told["also"] == [] and sim.qpos[12] == pytest.approx(0.48)
    assert sim.qpos[0:3].tolist() == pytest.approx([0.10, 0.30, 0.90]) and sim.qpos[20:23].tolist() == pytest.approx([0.20, -0.30, 0.90])


def test_every_thing_the_change_moved_is_a_change_of_the_hosts_for_the_evaluation_of_objects():
    sim, perturbation = _Trio(), _several()
    inner = SimpleNamespace(sim=sim)
    perturbation.after_step(inner, 1)
    sim.reach(x=0.20)
    applied = perturbation.after_step(inner, 2)

    changes = host_changes_of(applied)

    assert [change["object"] for change in changes] == ["thing_1", "thing_2", "thing_3"]
    assert all(change["native_step"] == 2 for change in changes)
    assert changes[2]["pose_after"][:3] == pytest.approx([0.25, -0.20, 0.90])


def test_a_change_of_the_sixth_kind_is_registered_with_a_situation_like_the_other_kinds(tmp_path):
    file = tmp_path / "several.json"
    file.write_text(json.dumps(SEVERAL), encoding="utf-8")

    told = skill_round.register_cases(
        tmp_path,
        "round-y",
        situations={"covered": {"variation": "v", "intent": "i", "scene": None, "perturbation": str(file)}},
        cases={"p-1": {"situation": "covered", "seed": 3, "group": "validation"}},
        by="operator",
        note="n",
    )

    assert told["situations"]["covered"]["perturbation_sha256"] == hashlib.sha256(file.read_bytes()).hexdigest()
    start = skill_round.case_start(tmp_path, "round-y", "p-1", groups=("validation",))["start"]
    spec = load_spec(start["perturbation"])
    assert spec.kind == "standing_objects_shifted_in_motion" and len(spec.also) == 2 and spec.after_hand_travel_m == 0.10
