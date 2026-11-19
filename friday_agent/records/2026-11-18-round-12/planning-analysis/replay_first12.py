"""Agent B, 2026-11-18 (CPU only): the first search of a recorded run, made again outside an episode from the recorded
first observation with the frozen skill model of a session, and compared with the search on record.
usage: replay_first12.py SESSION RUN [RUN ...]   (add --live to ask the CPU solver for poses no record holds)"""
import json
import sys

sys.path.insert(0, "/data/home/yanzezhang/friday-runs/agent-b-checks/2026-11-18-round-12/search")
import offline12 as off
from friday_agent.isolation.planner import Facts, Planner, ToolGate

args = [a for a in sys.argv[1:] if not a.startswith("--")]
session, runs = (args[0], args[1:]) if __name__ == "__main__" else (None, [])
live = off.live_pyroki() if ("--live" in sys.argv and __name__ == "__main__") else None


def first_state(space, obs):
    """What the program's own first observation leaves in its module state, as far as a search reads it."""
    f = obs["facts"]
    state = space["STATE"]
    j = f["joints"]["value"]
    state["start"] = {"p": f["ee"]["value"], "q": [0.0, 1.0, 0.0, 0.0], "j": list(j), "j_raw": list(j), "g": f.get("gripper", {}).get("value", 1.0)}
    state["observations"] = 1
    if "handle" in f and "closed_y" in f:
        h = f["handle"]["value"]
        state["closed"] = {"x": h["x"], "y": f["closed_y"]["value"], "z": h["z"], "x10": h.get("x10"), "source": "recorded first observation"}


def facts_of(obs):
    return Facts({name: {"value": item["value"], "source": "observed", "evidence": item.get("evidence", ""), "by": None, "observation": obs["index"]} for name, item in obs["facts"].items()})


def summary(search):
    last = search["passes"][-1]
    cons = last["considered"]
    return {
        "passes": len(search["passes"]), "considered": len(cons), "excluded": sorted(f"{c['skill']}.{c['excluded_by']}" for c in cons if c.get("excluded_by")),
        "complete": sorted((round(c["estimate"], 4), c["cost_steps"], ">".join(s["skill"] for s in c["steps"])) for c in last["complete"]),
        "chosen": None if search["chosen"] is None else [(s["skill"], s["key"][:60]) for s in search["chosen"]["steps"]],
        "estimate": None if search["chosen"] is None else round(search["chosen"]["estimate"], 4),
    }


for run in (runs if __name__ == "__main__" else ()):
    rows = off.observations(run)
    obs = next(r for r in rows if r.get("kind") == "observation")
    recorded = next(r for r in rows if r.get("kind") == "search")
    solver = off.Solver(runs=(run,), live=live)
    solver.current = obs["facts"]["joints"]["value"]
    model, options, space = off.load(session, solver)
    first_state(space, obs)
    told = []
    planner = Planner(model, options, gate=ToolGate(), note=told.append)
    planner.search(facts_of(obs))
    again = next(r for r in told if r.get("kind") == "search")
    a, b = summary(recorded), summary(again)
    print(f"## {run} with the model of {session}: the same as on record: {a == b}; solver answers {solver.calls}")
    if a != b:
        print("   on record:", json.dumps(a)[:900])
        print("   again    :", json.dumps(b)[:900])
    else:
        print("   ", json.dumps(b)[:700])
