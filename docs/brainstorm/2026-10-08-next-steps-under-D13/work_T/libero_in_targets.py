"""Read-only: for LIBERO-90/10 goals, list In/On targets that are articulated regions (drawer/microwave/cabinet), and
whether the init state has the articulated object open or closed -> tasks whose pick-place goal still needs an Open first."""
import os, re, sys, collections, json
root = sys.argv[1]
ART = re.compile(r"(cabinet|drawer|microwave|stove|faucet)", re.I)
res = {}
for suite in ("libero_90", "libero_10", "libero_goal"):
    d = os.path.join(root, suite)
    rows = []
    for f in sorted(os.listdir(d)):
        if not f.endswith(".bddl"):
            continue
        txt = open(os.path.join(d, f)).read()
        g = re.search(r"\(:goal(.*)\)\s*\)\s*$", txt, re.S).group(1)
        init = re.search(r"\(:init(.*?)\)\s*\(:goal", txt, re.S)
        init = init.group(1) if init else ""
        goal_atoms = re.findall(r"\((\w+)\s+([^\s\)]+)(?:\s+([^\s\)]+))?\)", g)
        init_atoms = re.findall(r"\((\w+)\s+([^\s\)]+)(?:\s+([^\s\)]+))?\)", init)
        art_targets = [(p, a, b) for p, a, b in goal_atoms if p.lower() in ("in", "on") and b and ART.search(b)]
        art_goals = [(p, a) for p, a, b in goal_atoms if p.lower() in ("open", "close", "turnon", "turnoff")]
        init_open = [(p, a) for p, a, b in init_atoms if p.lower() in ("open", "close", "turnon", "turnoff")]
        rows.append({"file": f, "art_place_targets": art_targets, "art_goals": art_goals, "init_art": init_open})
    n_art_place = sum(1 for r in rows if r["art_place_targets"])
    n_art_goal = sum(1 for r in rows if r["art_goals"])
    n_any = sum(1 for r in rows if r["art_place_targets"] or r["art_goals"])
    res[suite] = {"n": len(rows), "goal_places_into_articulated_region": n_art_place, "goal_has_open_close_turn": n_art_goal,
                  "either": n_any,
                  "examples_place_into_articulated": [ (r["file"], r["art_place_targets"], r["init_art"]) for r in rows if r["art_place_targets"]][:12]}
print(json.dumps(res, indent=1))
