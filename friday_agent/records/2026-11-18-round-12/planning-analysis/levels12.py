"""Agent B, 2026-11-18 (CPU only): why the complete plans of the exhaustive search (E2 of enumerate12.py) fall into a few
levels of estimate: for one plan of each level, the conditions of its relocations whose weight is below 1, and the
goal's weight. And which places the plans of each level use. usage: levels12.py SESSION RUN"""
import collections, json, sys
sys.path.insert(0, "/data/home/yanzezhang/friday-runs/agent-b-checks/2026-11-18-round-12/search")
sys.argv = [sys.argv[0]] + sys.argv[1:] + ["--live"]
import enumerate12 as en  # runs its loop for the runs given; here none is given to it
session, run = [a for a in sys.argv[1:] if not a.startswith("--")][:2]
en.session = session
search, solver, obs = en.one(run, "every_place", {"initial_candidates": 40, "max_candidates": 40, "max_expansions": 100000, "max_solver_calls": 100000}, None)
last = search["passes"][-1]
rows = {c["id"]: c for c in last["considered"]}
by_level = collections.defaultdict(list)
for c in last["complete"]:
    by_level[round(c["estimate"], 4)].append(c)
print(f"## {run}: {len(last['complete'])} complete plans; considered rows listed {len(last['considered'])} (+{last.get('considered_omitted', 0)} not listed)")
for level in sorted(by_level, reverse=True):
    plans = by_level[level]
    places = collections.Counter(tuple((s["binding"]["parameters"]["place_x"], s["binding"]["parameters"]["place_y"]) for s in p["steps"] if s["skill"] == "relocate_bottle") for p in plans)
    print(f"  estimate {level}: {len(plans)} plans; the places they use, in order: {dict(places)}")
    p0 = plans[0]
    for s in p0["steps"]:
        row = rows.get(s["id"])
        if row is None:
            print(f"     step {s['skill']}: its row is not in the listed part of the trace"); continue
        low = [(c["name"], c["status"], round(c["weight"], 4), c.get("basis"), (c.get("evidence") or "")[:110]) for c in row["conditions"] if c.get("weight", 1) < 1]
        print(f"     step {s['skill']} estimate after it {round(row.get('estimate', 0), 4)}; conditions below 1: {low}; goal {json.dumps(row.get('goal'))[:160] if row.get('goal') else None}")
