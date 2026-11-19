"""Agent B, 2026-11-18 (CPU only): the same three searches as enumerate12.py for the second task (one bottle, set down on
the cabinet): what the frozen model of that task offers from a recorded first observation. usage: bottle_task12.py RUN ..."""
import collections, json, sys
sys.path.insert(0, "/data/home/yanzezhang/friday-runs/agent-b-checks/2026-11-18-round-12/search")
runs = [a for a in sys.argv[1:] if not a.startswith("--")]
sys.argv = [sys.argv[0], "--live"]
import enumerate12 as en
en.session = "0015b"
for run in runs:
    print(f"## {run}, the model of 0015b")
    for label, kind, change, budget in (("E0 frozen generator, registered bounds", "frozen", {}, 120), ("E2 every place, wide bounds", "every_place", {"initial_candidates": 40, "max_candidates": 40, "max_expansions": 100000, "max_solver_calls": 100000}, None)):
        try:
            search, solver, obs = en.one(run, kind, change, budget)
        except Exception as error:
            print(f"   {label}: {type(error).__name__}: {str(error)[:300]}"); continue
        last = search["passes"][-1]
        comp = last["complete"]
        print(f"   {label}: passes {len(search['passes'])}; considered {len(last['considered'])}; expansions {[p.get('expansions') for p in search['passes']]}; complete plans {len(comp)}; estimates {dict(collections.Counter(round(c['estimate'], 4) for c in comp))}; costs {dict(collections.Counter(c['cost_steps'] for c in comp))}; solver {solver.calls}")
