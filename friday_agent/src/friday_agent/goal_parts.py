"""The parts of the benchmark's goal, step by step, read again from the simulator's states of the host's record. Host-only.

Framework 0.59.5 (the user's instruction of 2026-12-20, on the displacement of a thing carried by a closing drawer:
"investigate whether containment can be established independently of the complete task goal. For example, the
evaluator might evaluate the relevant containment predicate separately and measure displacement relative to the drawer
whenever the object is genuinely supported and carried by it").

The host's record keeps two things of every native step: the benchmark's reward, which says whether its **whole** goal
held, and the simulator's whole state. A goal may be several conjuncts ("put the chocolate pudding in the top drawer of
the cabinet and close it": the pudding is in the drawer's region, *and* the drawer is closed). The reward is then no
record of any one of them: it stays false while the pudding lies in the drawer and the drawer is being pushed shut,
and turns true when the drawer has arrived. Evaluation versions 6 and 8 (:mod:`friday_agent.handling`) took "the
benchmark's goal holds" for "the thing is inside the part that carries it", which is right for a goal of that one
conjunct and wrong for a goal that asks more.

This module reads each conjunct by itself, with nothing of its own: the benchmark's own environment of the run's task
is built on the CPU without a renderer, from the definition and the seed the host's record of the reset names; every
recorded state is put into it, and the benchmark's own predicate is asked of each conjunct of its own goal
(:class:`BenchmarkWorld`). No threshold, no region and no geometry is written here.

**What the benchmark judged a step by is one simulation substep older than the state the record keeps of it.** A
control step is twenty-five substeps; each computes where everything is from the positions it starts with and then
advances the positions, and the benchmark takes its reward after the last of them without computing the places
again. So the places a reward was judged by are those of the positions before the last substep, while the state the
record keeps is the positions after it (a joint a predicate reads directly, as whether a drawer is closed, is read as
it is after it). :meth:`BenchmarkWorld.show` puts the simulator into exactly that condition: the recorded positions
are taken one substep back by the recorded velocities (the integrator's own function, the other way), the places are
computed from them, and the positions are then set to the recorded ones. Found on the records replayed on 2026-12-20
(the 38 runs of the second campaign whose task puts a thing into a drawer): the goal replayed so is the recorded
reward at every one of the 48,040 steps compared.

The places the record keeps of the things are older by a substep or two, and not always by the same. The benchmark
takes an observation by a timer of its own, once in a control step. In the 35 of those runs whose scene the seed laid
out it took it at the last substep: shown one substep back, the states put the placed thing within 2e-17 m of where
the record has it at every step (shown as they are recorded, they put a thing carried at 5 cm/s 0.14 mm off). In two
of the three that began from a saved state the record's places are nearest those of two substeps back, up to 0.2 mm
off while the thing moves. A thing is therefore compared with where the record has it to within its own movement
over the control step and a millimetre, and how far apart they were at most, and at how many steps they agree to the
last digit, is told.

What comes of the replay is checked against the record before it is used (:func:`read`):

* the simulator's state has the size the record's states have, and every joint lies where the record's table of joints
  says it lies (the same model);
* for a run whose scene the seed laid out, the environment, seeded and reset as the run was and left to settle for
  the run's settle steps, is in the state the record starts in (the same layout: the seed places the fixtures too,
  which no state holds, and a region of a fixture is where the fixture is);
* where the caller gives the positions the record keeps of the things, each is where the replayed state puts the
  thing, to within the thing's own movement over that control step and a millimetre, at every step (the same state,
  read the same way), and at how many steps it is there to the last digit is told;
* the conjunction of the replayed conjuncts is compared with the reward of the record at every step, and the steps at
  which they differ are told (``differs_from_the_record_at``). A caller does not rely on a replay that differs
  anywhere: what it says of one conjunct is then not what the benchmark would have said.

Nothing here is public: a conjunct, its series and what the replay found stay below ``host_only``, and no value of
them goes to a role, a hand-over or a recovery. Nothing is written by this module.
"""

from __future__ import annotations

import contextlib
import hashlib
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from friday_agent.host_record import HOST_RECORD
from friday_agent.rows import load_array, read_rows

IN = "in"
# The same state read the same way: a thing is where the record has it to within its own movement over the control step and this
# much; and "to the last digit" is this much for the arithmetic. Numerical identities, not references of the evaluation.
POSITION_TOLERANCE_M = 1e-3
POSITION_EXACT_M = 1e-8
START_TOLERANCE = 1e-6  # the largest difference of any number of the state the seeded environment starts in from the record's
SETTLE_ACTION = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0)  # what the episode's adapter sends while the scene settles: no movement, the fingers open
HORIZON = 10**7  # the replay takes no step that counts: the benchmark's own horizon ends nothing


class BenchmarkWorld:
    """The benchmark's own environment of a run's task, on the CPU and without a renderer, as the run's reset made it.

    ``definition`` is the task's definition (the file the host's record of the reset names) and ``seed`` the seed of
    that reset. The environment is seeded and reset as the episode's adapter does it, so everything the seed places
    that is no part of a state (the fixtures) stands as it stood in the run. With ``settle_steps`` it is then left to
    settle as the adapter leaves it, and the state it is in afterwards is kept (``start``): the state a run of that
    seed started in. After that it is only shown states and asked the benchmark's own predicates: no step is
    simulated.
    """

    def __init__(self, definition: Path | str, seed: int, settle_steps: int | None = None) -> None:
        with contextlib.redirect_stdout(sys.stderr):  # what the benchmark prints while it builds its environment is no part of an answer
            try:
                from libero.envs.env_wrapper import ControlEnv
            except ImportError:
                from libero.libero.envs.env_wrapper import ControlEnv
            self.definition = Path(definition)
            self.seed = int(seed)
            self.env = ControlEnv(bddl_file_name=str(self.definition), has_renderer=False, has_offscreen_renderer=False, use_camera_obs=False, horizon=HORIZON)
            self.env.seed(self.seed)
            self.env.reset()
            self.start: np.ndarray | None = None
            if settle_steps is not None:
                for _ in range(settle_steps):
                    self.env.step(np.array(SETTLE_ACTION))
                self.start = np.array(self._inner.sim.get_state().flatten(), dtype=np.float64)

    @property
    def _inner(self) -> Any:
        return self.env.env

    def conjuncts(self) -> list[list[str]]:
        """The conjuncts of the benchmark's goal, as its definition of the task holds them."""
        return [[str(word) for word in conjunct] for conjunct in self._inner.parsed_problem["goal_state"]]

    def state_size(self) -> int:
        return int(np.asarray(self._inner.sim.get_state().flatten()).size)

    def joints(self) -> dict[str, list[int]]:
        """Where each joint lies in the positions of the state, as the host's record of a reset tells it."""
        model = self._inner.sim.model
        table: dict[str, list[int]] = {}
        for name in model.joint_names:
            address = model.get_joint_qpos_addr(name)
            first, end = address if isinstance(address, tuple) else (address, address + 1)
            table[str(name)] = [int(first), int(end)]
        return table

    def show(self, state: Sequence[float]) -> None:
        """Put the simulator into the condition the benchmark judged one recorded step in; nothing is simulated.

        The places of everything are those of the positions one substep before the recorded state (the recorded
        positions taken back by the recorded velocities with the integrator's own function), and the positions
        are the recorded ones: what the benchmark's observation and its reward read after the last substep of a
        control step.
        """
        import mujoco

        sim = self._inner.sim
        model = sim.model._model  # the simulator's own model, below the wrapper of the benchmark
        state = np.asarray(state, dtype=np.float64)
        positions, velocities = state[1 : 1 + model.nq], state[1 + model.nq : 1 + model.nq + model.nv]
        before = state.copy()
        earlier = np.array(positions)
        mujoco.mj_integratePos(model, earlier, np.array(velocities), -float(model.opt.timestep))
        before[1 : 1 + model.nq] = earlier
        sim.set_state_from_flattened(before)
        sim.forward()
        sim.data._data.qpos[:] = positions

    def holds(self, conjunct: Sequence[str]) -> bool:
        """What the benchmark's own predicate says of one conjunct in the state that is shown."""
        return bool(self._inner._eval_predicate(list(conjunct)))

    def position(self, thing: str) -> np.ndarray | None:
        """Where the simulator has a movable thing in the state that is shown; None for a name it has no thing of."""
        bodies = getattr(self._inner, "obj_body_id", {})
        if thing not in bodies:
            return None
        return np.array(self._inner.sim.data.body_xpos[bodies[thing]], dtype=np.float64)

    def close(self) -> None:
        with contextlib.suppress(Exception):
            self.env.close()


def _state(directory: Path, row: Mapping[str, Any]) -> np.ndarray:
    state = row.get("sim_state")
    if not isinstance(state, Mapping) or "$array" not in state:
        raise ValueError("a host row has no simulator state: the parts of the goal cannot be read again")
    return np.asarray(load_array(directory, state["$array"]), dtype=np.float64)


def read(
    host_directory: Path | str,
    *,
    settle_steps: int,
    world: Any = None,
    positions: Mapping[str, Sequence[Any]] | None = None,
) -> dict[str, Any]:
    """Every conjunct of the benchmark's goal at every public control step, from the simulator's states of the host's record.

    Public step 0 is the state the program started in (the state the host's record of the reset keeps, after the
    settle steps). ``world`` is the benchmark's environment of the run (None builds it from what the reset row
    names; a caller that reads several runs of one task and one seed may hand it on). ``positions`` are, by thing,
    the positions the record keeps at every public control step: each is compared with where the replayed state has
    the thing.

    ``ValueError`` when the record cannot be replayed: no state, another model than the record's, another layout than
    the run's, or a thing that is elsewhere than the record says. The steps at which the replayed goal differs from
    the reward of the record are told and refuse nothing by themselves: whoever reads a conjunct does not rely on a
    replay that has one.
    """
    directory = Path(host_directory)
    rows = read_rows(directory, HOST_RECORD)
    reset = next((row for row in rows if row["record"] == "reset" and row.get("source") == "episode"), None)
    if reset is None:
        raise ValueError("the host's record has no reset of an episode: the parts of the goal cannot be read again")
    made_here = world is None
    if made_here:
        if not reset.get("bddl_path") or type(reset.get("seed")) is not int:
            raise ValueError("the host's record of the reset names no definition and seed of the task: the benchmark's environment cannot be built again")
        if not Path(reset["bddl_path"]).is_file():
            raise ValueError(f"the definition the reset names is not there any more ({reset['bddl_path']}): the benchmark's environment cannot be built again")
        world = BenchmarkWorld(reset["bddl_path"], reset["seed"], settle_steps)
    try:
        first = _state(directory, reset)
        if world.state_size() != first.size:
            raise ValueError(f"the simulator's state has {world.state_size()} numbers and the record's has {first.size}: not the model of the run")
        start, start_apart = getattr(world, "start", None), None
        if start is not None and reset.get("init_mode") == "seeded":
            start_apart = float(np.max(np.abs(np.asarray(start, dtype=np.float64) - first)))
            if start_apart > START_TOLERANCE:
                raise ValueError(f"the environment seeded as the run was starts {start_apart:.6g} from the state the record starts in: not the layout of the run")
        table = reset.get("joints")
        if isinstance(table, Mapping) and {name: list(place) for name, place in table.items()} != world.joints():
            raise ValueError("the joints do not lie where the record's table of joints says: not the model of the run")
        conjuncts = world.conjuncts()
        states = [first] + [_state(directory, row) for row in rows if row["record"] == "step" and row["step"] > settle_steps]
        held: list[list[bool]] = [[] for _ in conjuncts]
        apart, beyond = 0.0, 0.0  # the largest distance of a thing from where the record has it, and the largest beyond its own movement over the step
        compared, exact = 0, 0
        before: dict[str, np.ndarray] = {}
        for index, state in enumerate(states):
            world.show(state)
            for place, conjunct in enumerate(conjuncts):
                held[place].append(world.holds(conjunct))
            for thing, series in (positions or {}).items():
                where = world.position(thing)
                if where is None:
                    continue
                distance = float(np.linalg.norm(where - np.asarray(series[index], dtype=np.float64)))
                moved = float(np.linalg.norm(where - before[thing])) if thing in before else 0.0
                apart, beyond = max(apart, distance), max(beyond, distance - moved)
                compared, exact = compared + 1, exact + (distance <= POSITION_EXACT_M)
                before[thing] = where
        if beyond > POSITION_TOLERANCE_M:
            raise ValueError(
                f"a thing is {beyond:.3g} m further from where the record has it than it moved over the control step: the record is not replayed as it was written"
            )
    finally:
        if made_here:
            world.close()
    samples = len(states)
    goal = [all(series[index] for series in held) for index in range(samples)]
    recorded = {0: None}  # the reset has no reward
    for row in rows:
        if row["record"] == "step" and row["step"] >= settle_steps:
            reward = row.get("reward")
            recorded[row["step"] - settle_steps] = bool(type(reward) in (int, float) and reward > 0)
    on_record = [recorded.get(index) for index in range(samples)]
    differs = [index for index in range(samples) if on_record[index] is not None and on_record[index] != goal[index]]
    definition = Path(reset["bddl_path"]) if reset.get("bddl_path") else None
    return {
        "conjuncts": conjuncts,
        "held": held,
        "goal": goal,
        "goal_on_record": on_record,
        "differs_from_the_record_at": differs,
        "steps_compared_with_the_record": sum(value is not None for value in on_record),
        "samples": samples,
        "world": {
            "definition": None if definition is None else str(definition),
            "definition_sha256": hashlib.sha256(definition.read_bytes()).hexdigest() if definition is not None and definition.is_file() else None,
            "seed": reset.get("seed"),
            "init_mode": reset.get("init_mode"),
            "state_size": int(first.size),
            "start_compared": start_apart is not None,
            "start_apart_by_at_most": start_apart,
            "things_compared": sorted(positions or {}),
            "things_apart_by_at_most_m": apart if positions else None,
            "steps_a_thing_was_compared_at": compared,
            "steps_it_was_where_the_record_has_it_to_the_last_digit": exact,
        },
    }


def conjuncts_in(parts: Mapping[str, Any], thing: str) -> list[int]:
    """Which conjuncts of the goal say that the thing is in something: ``in <thing> <where>``."""
    return [place for place, conjunct in enumerate(parts["conjuncts"]) if len(conjunct) == 3 and conjunct[0] == IN and conjunct[1] == thing]


def inside(parts: Mapping[str, Any], thing: str) -> list[bool]:
    """Whether the thing was in what the goal puts it in, at every public control step: the goal's own conjuncts ``in`` of the thing hold.

    ``ValueError`` when the goal has no such conjunct: a thing the goal puts in nothing is inside nothing by it.
    """
    places = conjuncts_in(parts, thing)
    if not places:
        raise ValueError(f"the benchmark's goal has no conjunct that puts {thing!r} in something: nothing says when it is inside")
    return [all(parts["held"][place][index] for place in places) for index in range(parts["samples"])]


def runs_of(flags: Sequence[bool]) -> list[list[int]]:
    """The stretches of samples over which a flag holds, each as its first and its last index: a series told shortly."""
    found: list[list[int]] = []
    for index, flag in enumerate(flags):
        if not flag:
            continue
        if found and found[-1][1] == index - 1:
            found[-1][1] = index
        else:
            found.append([index, index])
    return found
