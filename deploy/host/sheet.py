"""The host's sheet of one task of a campaign's sequence. Host side, CPU, no rendering.

    deploy/friday campaign sheet show TASK_ID       print the sheet; nothing is written
    deploy/friday campaign sheet write TASK_ID      register the task's development cases (once) and write the sheet (once)

What the registration of the task's cycle needs that the host establishes from the benchmark, by rules fixed before any run of the task
(the rules of rounds 35 to 40, unchanged; this is the operator's sheet40.py of round 40 at UIC with the names of the campaign in the place of
the round's). From the benchmark's own environment of the task: the movable things and the fixtures with their public names
(scene_world_pool.public_names); the goal the benchmark checks; and from it, by one rule for every task, what the task places:

  - the thing: the first argument of the first `on` or `in` of the goal whose first argument is a movable thing; a task whose goal
    names none (it opens, closes or switches something) places nothing;
  - how it ends: `upright`, read against how the thing stood at the start; `flat` (on either broad face) for a thing of a kind that
    lies on a broad face and has two alike (FLAT_KINDS), with the normal of that face in the thing's own frame as it lies at the start;
  - the part that slides, when the goal puts the thing into a drawer: the joint of that drawer and its axis at the start, with the
    registered rule that the thing is inside when the benchmark's goal holds.

The starts are the experiment's (`starts.seeds`, `starts.first`): development seeds of the pool. The looks are the look-only resets of
those cases, named here and made by `campaign looks`. Nothing here is told to a role but the public names and the instruction.
"""

from __future__ import annotations

import contextlib
import json
import sys

import numpy as np

import places as P
import scene_world_pool as W

from friday_agent import libero_episode, sequence, skill_round

FLAT_KINDS = ("cream_cheese", "butter", "chocolate_pudding")     # boxes that lie on a broad face and have two alike


def placed_of(pool: W.Pool, first: int) -> dict | None:
    goal = pool.inner.parsed_problem["goal_state"]
    found = next((item for item in goal if item[0] in ("on", "in") and item[1] in pool.inner.objects_dict), None)
    if found is None:
        return None
    thing = found[1]
    kind = W._INDEX.sub("", thing)
    told: dict = {"thing": thing, "ends": "flat" if kind in FLAT_KINDS else "upright"}
    pool.reset(first)
    if told["ends"] == "flat":
        up = W._rotation(pool.quat(thing)).T @ np.array([0.0, 0.0, 1.0])     # what points up at the start, in the thing's own frame
        axis = int(np.argmax(np.abs(up)))
        normal = [0.0, 0.0, 0.0]
        normal[axis] = 1.0
        told["normal_xyz"] = normal
    target = found[2] if len(found) > 2 else ""
    model = pool.sim.model
    stem = target.rsplit("_region", 1)[0]
    drawer = next((model.joint_id2name(j) for j in range(model.njnt) if model.joint_id2name(j) and stem and model.joint_id2name(j).startswith(stem) and model.jnt_type[j] == 2), None)
    if found[0] == "in" and drawer is not None:
        j = model.joint_name2id(drawer)
        axis = pool.sim.data.xmat[model.jnt_bodyid[j]].reshape(3, 3) @ model.jnt_axis[j]
        told["carrier"] = {"joint": drawer, "axis_xyz": [float(value) for value in axis], "inside_when": "the_benchmark_goal_holds"}
    return told


def sheet(task_id: int) -> dict:
    told = P.experiment()
    suite, tag = told["suite"], told["tag"]
    seeds, first = [int(seed) for seed in told["starts"]["seeds"]], int(told["starts"]["first"])
    task = next(item for item in sequence.pool(suite) if item["id"] == task_id)
    pool = W.Pool(suite, task_id)
    name = sequence.task_name(task_id)
    placed = placed_of(pool, first)
    return {
        "task": name, "task_id": task_id, "plan": libero_episode.pool_plan_name(suite, task_id), "language": task["language"], "definition_sha256": task["definition_sha256"],
        # Framework 0.55.0: in a pool of several suites, the suite the task is of and the benchmark's number of it there (`task_id` is the pool's number, which says both).
        **({"benchmark": {"suite": task["suite"], "task_id": task["task_id"]}} if "suite" in task else {}),
        "movable": sorted(pool.things.values()), "references": sorted({*pool.things.values(), *pool.fixtures.values()}),
        # Framework 0.52.0: the surfaces the benchmark itself names on a fixture, which a placement `on` may name where the Proposer's harness is of its
        # second version, and the margin by which the adapter widens the part of the table it uses for a placement by outline. Read by no earlier registration.
        "surfaces": sorted(pool.surfaces()), "area_margin_m": W.AREA_MARGIN_M,
        "names": {"things": pool.things, "fixtures": pool.fixtures, "rule": "the benchmark's name without its number and with spaces; the number is kept where two things share the rest"},
        "goal_the_benchmark_checks": pool.inner.parsed_problem["goal_state"], "moved_thing": None if placed is None else placed["thing"], "placed": placed,
        "placed_rule": "the first `on` or `in` of the goal whose first argument is a movable thing; `upright` against the start unless the thing is of a kind that lies flat with two broad faces alike; the drawer's joint as the carrier when the goal puts it into a drawer",
        "starts": {f"d{seed}": {"native_seed": seed, "look": f"{tag}-{name}-look-{seed}"} for seed in seeds}, "cases_label": f"{tag}-{name}-dev", "first_start": f"d{first}",
        "starts_rule": "development seeds of the pool, as the experiment's configuration names them; one is the start of the first program",
    }


def target_of(name: str):
    return P.HOST / json.loads(P.registration().read_text(encoding="utf-8"))["dir"] / "sheets" / f"{name}.host.json"


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] not in ("show", "write"):
        raise SystemExit("sheet show|write TASK_ID")
    command, task_id = sys.argv[1], int(sys.argv[2])
    with contextlib.redirect_stdout(sys.stderr):      # what the benchmark prints while it builds its environment is no part of the answer
        told = sheet(task_id)
    target = target_of(told["task"])
    if command == "show":
        print(json.dumps({**told, "would_write": str(target), "exists": target.exists()}, indent=1))
        return 0
    if target.exists():
        raise SystemExit(f"{target} exists: a sheet is written once")
    by = P.experiment()["by"]
    cases_file = P.HOST / "dev" / f"cases-{told['cases_label']}.json"
    if not cases_file.exists():
        skill_round.register_cases(
            P.HOST, told["cases_label"], situations={"native": {"variation": "a development start of the benchmark, as it is", "intent": "the native development starts of a task of the sequence, placed for development seeds of the pool", "scene": None}},
            cases={case: {"situation": "native", "seed": start["native_seed"], "group": "development"} for case, start in told["starts"].items()}, by=by,
            note=f"the sequence {P.experiment()['tag']}: the native development starts of {told['task']}",
        )
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    target.write_text(json.dumps(told, indent=1), encoding="utf-8")
    target.chmod(0o600)
    print(json.dumps({"sheet": str(target), "sha256": P.sha256(target), "task": told["task"], "plan": told["plan"], "placed": told["placed"], "movable": told["movable"], "references": told["references"],
                      "cases": told["cases_label"], "looks_to_make": [start["look"] for start in told["starts"].values()]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
