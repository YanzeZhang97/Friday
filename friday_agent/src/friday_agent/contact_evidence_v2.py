"""The evidence of evaluation version 11: version 10's, with how the fingers hold a thing and a longer look at what the robot leaves behind. Host-only.

Framework 0.60.0, the user's second instruction of 2026-12-20 ("Complete the three outstanding evaluation
improvements": grasps kept by outward finger pressure, the release told from a slip and from a loss of control, and a
physically meaningful assessment of a stable placement). ``docs/research/quality-evaluation-0.60.0-v11.md`` is the
specification; this module is its section 2.

:mod:`friday_agent.contact_evidence` (schema 1) is frozen with version 10 and is not changed. This module reads the
same four things of a record (the scene, the simulator's state at every control step, the benchmark's goal at every
step, the host's own changes) through that module's own scene, and keeps of each state everything schema 1 keeps,
computed by schema 1's code, and beside it:

* for each thing, **which of the two fingers touches it**, and the **sense** in which both hold it when both do: a
  *pinch* when each finger pushes the thing towards the other finger, a *spread* when each pushes it away from the
  other (the fingers stand inside a mug and press its wall outwards). The sense is the sign of
  ``(n1 - n2) . (c2 - c1)``, with ``n`` the direction a finger's contacts push the thing in and ``c`` where they
  touch it: no number is chosen;
* **where the hand is**, so that a thing's motion can be measured in the hand's own frame;
* **the continuation over five horizons** instead of one. The first horizon is version 10's continuation, step for
  step (the same simulation from the same state), and it is what the primary reading reads; the forces of the
  contacts are read where it ends. The other four are read by one measurement that decides nothing: whether a thing
  that stays for one horizon stays for five.

Nothing of a campaign is written, and no model is asked.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent import contact_evidence as first
from friday_agent.contact_evidence import NotReconstructable, Scene, build_scene, states_on_record

SCHEMA = 2
EVIDENCE_FILE = "contact_evidence.v2.npz"
# The continuation is simulated for this many horizons; the primary reading reads the first one.
LONG_HORIZONS = 5
PINCH, SPREAD = 1, -1
_THING_SERIES = (*first._THING_SERIES, "finger_touch", "sense")
_CONTINUED_SERIES = first._CONTINUED_SERIES

__all__ = ["EVIDENCE_FILE", "LONG_HORIZONS", "NotReconstructable", "PINCH", "SCHEMA", "SPREAD", "Scene2", "as_schema_1", "build_scene", "extract", "load", "read_states", "save"]


class Scene2(Scene):
    """Schema 1's scene, which also tells of each thing which finger touches it and in which sense the two hold it."""

    def _finger_holds(self) -> dict[str, dict[str, Any]]:
        d = self.d
        count = int(d.ncon)
        told: dict[str, dict[str, Any]] = {name: {"finger_touch": np.zeros(2, dtype=bool), "sense": 0} for name in self.things}
        if count == 0:
            return told
        contact = d.contact
        kept = np.flatnonzero(np.array(contact.exclude[:count]) == 0)
        if len(kept) == 0:
            return told
        geoms = np.array(contact.geom[:count], dtype=np.int64)[kept]
        normals = np.array(contact.frame[:count], dtype=np.float64)[:, :3][kept]
        places = np.array(contact.pos[:count], dtype=np.float64)[kept]
        first_entity, second_entity = self.geom_entity[geoms[:, 0]], self.geom_entity[geoms[:, 1]]
        for name in self.things:
            me = self.index_of[name]
            as_first, as_second = (first_entity == me) & (second_entity != me), (second_entity == me) & (first_entity != me)
            if not (as_first.any() or as_second.any()):
                continue
            other = np.concatenate([second_entity[as_first], first_entity[as_second]])
            push = np.concatenate([-normals[as_first], normals[as_second]])  # as it pushes this thing
            place = np.concatenate([places[as_first], places[as_second]])
            masks = [other == finger for finger in self.finger_entities]
            touch = np.array([bool(mask.any()) for mask in masks], dtype=bool)
            sense = 0
            if touch.all():
                pushes = [push[mask].sum(axis=0) for mask in masks]
                lengths = [float(np.linalg.norm(value)) for value in pushes]
                if all(length > 0.0 for length in lengths):
                    across = place[masks[1]].mean(axis=0) - place[masks[0]].mean(axis=0)
                    towards = float((pushes[0] / lengths[0] - pushes[1] / lengths[1]) @ across)
                    sense = PINCH if towards > 0.0 else (SPREAD if towards < 0.0 else 0)
            told[name] = {"finger_touch": touch, "sense": int(sense)}
        return told

    def read(self) -> dict[str, Any]:
        told = super().read()  # everything schema 1 reads, by its own code
        for name, more in self._finger_holds().items():
            told[name].update(more)
        return told

    def hand(self) -> tuple[np.ndarray, np.ndarray]:
        return np.array(self.d.xpos[self.hand_body], dtype=np.float64), np.array(self.d.xmat[self.hand_body], dtype=np.float64).reshape(3, 3)


def continuation(scene: Scene2, last_state: np.ndarray, steps: int, long_steps: int, carried: Mapping[str, Any], supporters: Mapping[str, int], poses: tuple[np.ndarray, np.ndarray]) -> dict[str, Any]:
    """The scene simulated on from the last state with the robot taken away, for ``long_steps`` control steps.

    As :func:`friday_agent.contact_evidence.continuation` does it, step for step: the robot's parts collide with
    nothing and are held where they are, and the solver starts cold. The forces of the contacts and what touches
    each thing are read after ``steps`` control steps (the horizon of the primary reading) and again at the end.
    """
    mujoco, m, d = scene.mujoco, scene.m, scene.d
    contype, conaffinity = np.array(m.geom_contype), np.array(m.geom_conaffinity)
    scene.set(last_state)
    held = np.array(d.qpos[scene.robot_qpos], dtype=np.float64)
    told: dict[str, Any] = {"steps": int(steps), "long_steps": int(long_steps), "goal": [], "things": {name: {key: [] for key in _CONTINUED_SERIES} for name in scene.things}}
    frames = {name: first._copy(carried[name]) for name in scene.things}
    before_supporter = dict(supporters)
    before = poses
    unstable = [int(getattr(mujoco.mjtWarning, name)) for name in first._UNSTABLE]
    warned = sum(int(d.warning[kind].number) for kind in unstable)
    try:
        m.geom_contype[scene.robot_geoms] = 0
        m.geom_conaffinity[scene.robot_geoms] = 0
        d.qacc_warmstart[:] = 0.0
        d.ctrl[:] = 0.0
        d.qvel[scene.robot_dofs] = 0.0
        mujoco.mj_forward(m, d)
        for step in range(1, int(long_steps) + 1):
            for _ in range(scene.substeps):
                mujoco.mj_step(m, d)
                d.qpos[scene.robot_qpos] = held
                d.qvel[scene.robot_dofs] = 0.0
            mujoco.mj_forward(m, d)
            read, now = Scene.read(scene), scene.body_poses()
            told["goal"].append(scene.goal())
            for name, entry in read.items():
                frames[name].step(before_supporter[name], entry["supporter"], before, now)
                kept = told["things"][name]
                for key in ("com", "pos", "rot", "supporter"):
                    kept[key].append(entry[key])
                kept["com_s"].append(frames[name].place(entry["com"]))
                kept["pos_s"].append(frames[name].place(entry["pos"]))
                kept["rot_s"].append(frames[name].facing(entry["rot"]))
                before_supporter[name] = entry["supporter"]
            before = now
            if step in (int(steps), int(long_steps)):
                lifts = scene.shares()
                late = "" if step == int(steps) else "_long"
                for name in scene.things:
                    told["things"][name]["upward_n" + late] = {other: float(value) for other, value in sorted(lifts[name].items())}
                    told["things"][name]["touching_at_end" + late] = read[name]["touching"]
                # The simulator starts a state again from the model's own when its numbers leave it: a continuation in which it did says nothing.
                told["simulator_warnings" + late] = sum(int(d.warning[kind].number) for kind in unstable) - warned
    finally:
        m.geom_contype[:] = contype
        m.geom_conaffinity[:] = conaffinity
        scene.set(last_state)
    return told


def read_states(scene: Scene2, states: Sequence[np.ndarray], goal: Sequence[bool], *, continuation_steps: int, host_changes: Sequence[Mapping[str, Any]] = (), settle_steps: int = 0) -> dict[str, Any]:
    """The evidence of a sequence of states of one scene: every state replayed, and the continuation after the last.

    As :func:`friday_agent.contact_evidence.read_states`, with the two series of the fingers for each thing, the
    hand's place, and the continuation over :data:`LONG_HORIZONS` horizons.
    """
    for state in states:
        if len(state) != scene.state_length:
            raise NotReconstructable(f"a state of the record has {len(state)} numbers, and the scene's model has {scene.state_length}")
    count = len(states)
    things: dict[str, dict[str, Any]] = {name: {key: [] for key in _THING_SERIES} for name in scene.things}
    touching: dict[str, list[list[Any]]] = {name: [] for name in scene.things}
    frames = {name: first._Carried() for name in scene.things}
    aperture, replayed, judged, hand_rot, hand_pos = [], [], [], [], []
    before, before_supporter = None, {name: -1 for name in scene.things}
    for index, state in enumerate(states):
        judged.append(scene.goal_as_judged(state))
        scene.set(state)
        read, now = scene.read(), scene.body_poses()
        aperture.append(scene.aperture())
        replayed.append(scene.goal())
        hand_rot.append(now[1][scene.hand_body])
        hand_pos.append(now[0][scene.hand_body])
        for name, entry in read.items():
            if before is not None:
                frames[name].step(before_supporter[name], entry["supporter"], before, now)
            kept = things[name]
            for key in ("com", "pos", "rot", "grasped", "squeeze", "touched", "airborne", "supporter", "finger_touch", "sense"):
                kept[key].append(entry[key])
            kept["com_s"].append(frames[name].place(entry["com"]))
            kept["pos_s"].append(frames[name].place(entry["pos"]))
            kept["rot_s"].append(frames[name].facing(entry["rot"]))
            if touching[name] and touching[name][-1][2] == entry["touching"]:
                touching[name][-1][1] = index
            else:
                touching[name].append([index, index, entry["touching"]])
            before_supporter[name] = entry["supporter"]
        before = now
    continued = continuation(scene, states[-1], continuation_steps, LONG_HORIZONS * continuation_steps, frames, before_supporter, before) if continuation_steps > 0 else None
    evidence: dict[str, Any] = {
        "schema": SCHEMA,
        "control_dt_s": scene.control_dt,
        "samples": count,
        "aperture": np.array(aperture, dtype=np.float64),
        "goal": np.array([bool(value) for value in goal], dtype=bool),
        "goal_replayed": np.array(replayed, dtype=bool),
        "goal_as_judged": np.array(judged, dtype=bool),
        "hand_rot": np.array(hand_rot, dtype=np.float64),
        "hand_pos": np.array(hand_pos, dtype=np.float64),
        "entities": list(scene.entities),
        "bodies": {str(body): owner for body, owner in enumerate(scene.owner_of_body)},
        "fixtures": list(scene.fixtures),
        "placements": scene.placements(),
        "goal_of_the_benchmark": [list(item) for item in scene.inner.parsed_problem["goal_state"]],
        "things": {},
        "continuation": None,
        "host_changes": [],
        "model_fingerprint": scene.fingerprint(),
    }
    for name, kept in things.items():
        evidence["things"][name] = {
            **{key: np.array(kept[key]) for key in _THING_SERIES},
            "corners": scene.corners[name],
            "mass_kg": scene.mass[name],
            "touching": touching[name],
        }
    if continued is not None:
        evidence["continuation"] = {
            "steps": continued["steps"],
            "long_steps": continued["long_steps"],
            "simulator_warnings": continued["simulator_warnings"],
            "simulator_warnings_long": continued["simulator_warnings_long"],
            "goal": np.array(continued["goal"], dtype=bool),
            "things": {
                name: {
                    **{key: np.array(kept[key]) for key in _CONTINUED_SERIES},
                    **{key: kept[key] for key in ("upward_n", "touching_at_end", "upward_n_long", "touching_at_end_long")},
                }
                for name, kept in continued["things"].items()
            },
        }
    for change in host_changes:
        name = change["object"]
        if name not in things:
            raise NotReconstructable(f"the host's change names {name!r}, which is no movable thing of the scene")
        evidence["host_changes"].append({"object": name, "native_step": int(change["native_step"]), "sample": first._first_sample_after(evidence["things"][name]["pos"], change, settle_steps)})
    return evidence


def as_schema_1(evidence: Mapping[str, Any]) -> dict[str, Any]:
    """The evidence as schema 1 has it, for an evaluation that reads schema 1 (version 10): the first horizon of the continuation, and what was read where it ends."""
    told = dict(evidence)
    continued = evidence.get("continuation")
    if continued is not None:
        steps = int(continued["steps"])
        told["continuation"] = {
            "steps": steps,
            "simulator_warnings": continued["simulator_warnings"],
            "goal": np.asarray(continued["goal"])[:steps],
            "things": {
                name: {**{key: np.asarray(kept[key])[:steps] for key in _CONTINUED_SERIES}, "upward_n": kept["upward_n"], "touching_at_end": kept["touching_at_end"]}
                for name, kept in continued["things"].items()
            },
        }
    told["schema"] = first.SCHEMA
    return told


def continuation_problems(evidence: Mapping[str, Any]) -> list[str]:
    """Why the first horizon of the continuation says nothing, if it does (as schema 1 asks it of its continuation)."""
    return first.continuation_problems(as_schema_1(evidence))


def extract(host_directory: Path | str, reference: Mapping[str, Any], *, scene: Scene2 | None = None) -> dict[str, Any]:
    """The evidence of one episode on record, with the checks of its reconstruction (as :func:`friday_agent.contact_evidence.extract`).

    The scene is built anew for every episode from the record's own name of the task and its seed, and closed
    afterwards. An episode that cannot be put back at all raises :class:`NotReconstructable`; one that can and fails
    a check is returned with ``checks.reconstructable`` false and why.
    """
    record = states_on_record(host_directory)
    seeded = record["init_mode"] == "seeded" and not record["scene_variant"] and scene is None
    built = None
    if scene is None:
        if not record["bddl_path"] or record["seed"] is None:
            raise NotReconstructable("the record names no task definition or no seed")
        if not Path(record["bddl_path"]).is_file():
            raise NotReconstructable(f"the task definition of the record is not on this host: {record['bddl_path']}")
        built = build_scene(record["bddl_path"], record["seed"])
    try:
        scene = scene if built is None else Scene2(built)
        start: dict[str, np.ndarray] = {}
        if built is not None and seeded:
            # The episode's adapter lets the scene settle before the program starts: the same steps, with nothing moved and the fingers open.
            for _ in range(int(record["settle_steps"])):
                built.step(list(first.SETTLE_ACTION))
            scene.sim.forward()
            start = {name: np.array(scene.d.subtree_com[body], dtype=np.float64) for name, body in scene.things.items()}
        evidence = read_states(scene, record["states"], record["goal"], continuation_steps=first.continuation_steps_of(reference, scene.control_dt), host_changes=record["host_changes"], settle_steps=record["settle_steps"])
        # The first state on record is the one the scene settled into: no step of the program left it, and its reward is not compared.
        agreement = float(np.mean(evidence["goal"][1:] == evidence["goal_as_judged"][1:])) if evidence["samples"] > 1 else 1.0
        apart = max(float(np.linalg.norm(evidence["things"][name]["com"][0] - start[name])) for name in start) if seeded and start else None
        why = continuation_problems(evidence)
        if agreement < first.GOAL_AGREEMENT_MIN:
            why.append(f"the goal the replay computes agrees with the recorded one on {agreement:.4f} of the steps, below {first.GOAL_AGREEMENT_MIN}")
        if apart is not None and apart > first.START_AGREEMENT_M:
            why.append(f"after the seeded reset and the settle steps a thing is {apart:.4f} m from where the record's first state has it, above {first.START_AGREEMENT_M}")
        evidence["checks"] = {
            "goal_agreement": agreement, "goal_agreement_of_the_states_as_recorded": float(np.mean(evidence["goal"][1:] == evidence["goal_replayed"][1:])) if evidence["samples"] > 1 else 1.0,
            "start_agreement_m": apart, "seeded_start": bool(seeded), "reconstructable": not why, "why": why,
        }
        evidence["scene"] = {key: record[key] for key in ("bddl_path", "seed", "init_mode", "task_ref", "scene_variant", "settle_steps")}
        return evidence
    finally:
        if built is not None:
            built.close()


save = first.save
load = first.load
