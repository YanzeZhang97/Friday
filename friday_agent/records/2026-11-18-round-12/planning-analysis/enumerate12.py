"""Agent B, 2026-11-18 (CPU only): what the unchanged planner finds from a recorded first observation when the frozen
generator of the shared skill offers every place the task names instead of the first that passes.

The frozen generator (`relocate_candidates`) offers one candidate for each bottle: the first of the task's places that is
clear and has a hand turn with enough joint margin. Here the same frozen code is called once for each place (the task's
`task_places` narrowed to that one place for the call), so every candidate is the frozen code's own: its place test, its
choice of the hand turn, its carry height. Nothing of the model is rewritten. Three searches from the same observation:
  E0  the frozen generator, the registered bounds                    (what an episode does)
  E1  every place, the registered bounds                             (3 then 6 candidates, 120 expansions, 120 solver calls)
  E2  every place, bounds wide enough to be exhaustive               (to count what there is)
For every complete plan of E2: the planner's own estimate and cost, and three quantities read from its bindings that the
model does not give the planner: the summed carry distance, the smallest joint margin of a chosen hand turn, and the
smallest distance between two places it uses.
usage: enumerate12.py SESSION RUN [RUN ...] [--live]"""
import collections
import json
import math
import re
import sys

sys.path.insert(0, "/data/home/yanzezhang/friday-runs/agent-b-checks/2026-11-18-round-12/search")
import offline12 as off
from friday_agent.isolation.planner import Bounds, Facts, Planner, ToolGate
from replay_first12 import facts_of, first_state  # noqa: E402  (the two helpers; its module-level loop does nothing without arguments)

args = [a for a in sys.argv[1:] if not a.startswith("--")]
session, runs = (args[0], args[1:]) if len(args) > 0 else (None, [])
LIVE = "--live" in sys.argv


def every_place(space):
    frozen, real_places = space["relocate_candidates"], space["task_places"]

    def generator(facts, limit, history):
        try:
            wanted = space["task_bottles"](facts) or []
        except Exception:
            wanted = []
        n = max((len(real_places(facts, b, history) or []) for b in wanted), default=0)
        out, seen = [], set()
        for i in range(n):
            space["task_places"] = lambda f, b, h, i=i: (real_places(f, b, h) or [])[i : i + 1]
            try:
                for cand in frozen(facts, 10**6, history):
                    k = json.dumps(cand, sort_keys=True, default=str)
                    if k not in seen:
                        seen.add(k)
                        out.append(cand)
            finally:
                space["task_places"] = real_places
        return out[:limit]

    return generator


def one(run, generator_kind, bounds_change, budget):
    rows = off.observations(run)
    obs = next(r for r in rows if r.get("kind") == "observation")
    solver = off.Solver(runs=(run,), live=off.live_pyroki() if LIVE else None, budget=budget)
    solver.current = obs["facts"]["joints"]["value"]
    model, options, space = off.load(session, solver)
    first_state(space, obs)
    if generator_kind == "every_place":
        for skill in model["skills"]:
            if skill["name"] == "relocate_bottle":
                skill["candidates"] = every_place(space)
    options = json.loads(json.dumps(options))
    options["bounds"].update(bounds_change)
    told = []
    planner = Planner(model, options, gate=ToolGate(), note=told.append)
    planner.search(facts_of(obs))
    search = next(r for r in told if r.get("kind") == "search")
    return search, solver, obs


def plan_numbers(plan):
    dist, margins, places = 0.0, [], []
    for s in plan["steps"]:
        if s["skill"] != "relocate_bottle":
            continue
        p = s["binding"]["parameters"]
        dist += math.hypot(p["place_x"] - p["x"], p["place_y"] - p["y"])
        places.append((p["place_x"], p["place_y"]))
        m = re.search(r"yaw margins (\[\[.*?\]\])", s["binding"].get("evidence", ""))
        if m:
            try:
                log = json.loads(m.group(1).replace("None", "null"))
                chosen = [e[1] for e in log if e[0] == p.get("yaw") and e[1] is not None]
                if chosen:
                    margins.append(chosen[0])
            except Exception:
                pass
    apart = min((math.dist(a, b) for i, a in enumerate(places) for b in places[i + 1 :]), default=None)
    return round(dist, 3), (round(min(margins), 3) if margins else None), (round(apart, 3) if apart is not None else None), places


for run in (runs if __name__ == "__main__" else ()):
    print(f"## {run}, the model of {session}")
    for label, kind, change, budget in (
        ("E0 frozen generator, registered bounds", "frozen", {}, 120),
        ("E1 every place, registered bounds", "every_place", {}, 120),
        ("E2 every place, wide bounds", "every_place", {"initial_candidates": 40, "max_candidates": 40, "max_expansions": 100000, "max_solver_calls": 100000}, None),
    ):
        try:
            search, solver, obs = one(run, kind, change, budget)
        except Exception as error:
            print(f"   {label}: {type(error).__name__}: {str(error)[:200]}")
            continue
        last = search["passes"][-1]
        cons, comp = last["considered"], last["complete"]
        est = collections.Counter(round(c["estimate"], 4) for c in comp)
        cost = collections.Counter(c["cost_steps"] for c in comp)
        seqs = collections.Counter(">".join(s["skill"] for s in c["steps"]) for c in comp)
        print(f"   {label}: passes {len(search['passes'])}; considered {len(cons)} (+{last.get('considered_omitted', 0)} not listed); expansions {[p.get('expansions') for p in search['passes']]}; stopped by {[p.get('stopped_by') for p in search['passes']]}; "
              f"complete plans {len(comp)}; estimates {dict(est)}; costs {dict(cost)}; sequences {dict(seqs)}; solver answers {solver.calls}")
        if search["chosen"] is not None:
            d, m, apart, places = plan_numbers(search["chosen"])
            print(f"      chosen: estimate {round(search['chosen']['estimate'], 4)}, carry distance {d} m, smallest margin {m}, places {places}, apart {apart}; why: {search['why'][:160]}")
        else:
            print(f"      chosen: none; why: {search['why'][:200]}")
        if label.startswith("E2") and comp:
            nums = [plan_numbers(c) for c in comp]
            ds = sorted(n[0] for n in nums)
            ms = sorted(n[1] for n in nums if n[1] is not None)
            ap = sorted(n[2] for n in nums if n[2] is not None)
            print(f"      over the {len(comp)} complete plans: carry distance {ds[0]} to {ds[-1]} m (median {ds[len(ds)//2]}); smallest joint margin {ms[0] if ms else None} to {ms[-1] if ms else None}; places apart {ap[0] if ap else None} to {ap[-1] if ap else None}")
            distinct = sorted({(n[0], n[1], n[2]) for n in nums})
            print(f"      distinct (distance, margin, apart): {len(distinct)}; first few {distinct[:6]}")
