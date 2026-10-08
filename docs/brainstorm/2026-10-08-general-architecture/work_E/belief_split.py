# S's question (iii): how much of belief.py is identity-specific? Manual line ranges (inclusive), from reading the file.
ranges = {
    "generic: docstring/imports, Witness record, SceneBelief container + to_dict": [(1, 9), (36, 45), (150, 155), (195, 197)],
    "identity: constants for extent checks, shape_bin/ordered_extent": [(10, 35)],
    "identity: Candidate (rigid-object pose hypothesis)": [(46, 68)],
    "identity: ObjectBelief (votes, leader, status rule, refuted/excluded/human)": [(69, 149)],
    "identity: duplicate-claim D over leaders' xy": [(156, 176)],
    "task: clearance_bin (pick-place Act key via layouts.band_of)": [(177, 194)],
    "identity: extent checks (clusters, depth gap, gripper, environment)": [(198, 228)],
}
n_file = sum(1 for _ in open("/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/belief.py"))
tot = {}
covered = set()
for k, rs in ranges.items():
    s = 0
    for a, b in rs:
        s += b - a + 1
        covered |= set(range(a, b + 1))
    tot[k] = s
assert covered == set(range(1, n_file + 1)), (sorted(set(range(1, n_file + 1)) - covered), n_file)
g = sum(v for k, v in tot.items() if k.startswith("generic"))
i = sum(v for k, v in tot.items() if k.startswith("identity"))
t = sum(v for k, v in tot.items() if k.startswith("task"))
print(f"belief.py {n_file} lines: generic {g} ({g/n_file:.0%}), identity-specific {i} ({i/n_file:.0%}), task-specific {t} ({t/n_file:.0%})")
