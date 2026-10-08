"""Read-only: per LIBERO suite, which skills beyond rigid pick-place each task's goal implies.
interior = placing In/On a drawer/microwave interior region (needs that container open; LIBERO containers start closed
unless init says (Open ...)). explicit = Open/Close/Turnon/Turnoff in the goal. Surfaces like cabinet top_side or stove
cook_region are plain support surfaces (pick-place)."""
import os, re, sys, json, collections
root = sys.argv[1]
INTERIOR = re.compile(r"(cabinet_\d+_(top|middle|bottom)_region|microwave_\d+_heating_region)")
def atoms(block):
    return [(m.group(1).lower(), m.group(2), m.group(3)) for m in re.finditer(r"\((\w+)\s+([^\s\(\)]+)(?:\s+([^\s\(\)]+))?\)", block)]
res = {}
for suite in ("libero_90", "libero_10", "libero_goal", "libero_object", "libero_spatial"):
    d = os.path.join(root, suite); cat = collections.Counter(); ex = collections.defaultdict(list)
    for f in sorted(os.listdir(d)):
        if not f.endswith(".bddl"): continue
        t = open(os.path.join(d, f)).read()
        gi = t.find("(:goal"); ii = t.find("(:init")
        goal = atoms(t[gi:]); init = atoms(t[ii:gi])
        opened = {a for p, a, b in init if p == "open"}
        need = set()
        for p, a, b in goal:
            if p in ("open", "close", "turnon", "turnoff"):
                need.add(p)
            if p in ("in", "on") and b and INTERIOR.search(b):
                cont = b
                if cont not in opened and not any(cont.startswith(o) or o.startswith(cont.split("_heating")[0]) for o in opened):
                    need.add("open(implied)")
                else:
                    need.add("place-into-open-container")
        key = "pick-place only" if not need else "+".join(sorted(need))
        cat[key] += 1; ex[key].append(f)
    res[suite] = {"n": sum(cat.values()), "categories": dict(cat.most_common()),
                  "non_pp_fraction": round(1 - cat["pick-place only"] / sum(cat.values()), 3)}
print(json.dumps(res, indent=1))
