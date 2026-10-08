"""Read-only: classify LIBERO-90 / LIBERO-10 tasks by the goal predicates in their BDDL (:goal) -- which need non-pick-place skills."""
import os, re, sys, collections, json
root = sys.argv[1]
out = {}
for suite in ("libero_90", "libero_10", "libero_object", "libero_spatial", "libero_goal"):
    d = os.path.join(root, suite)
    if not os.path.isdir(d):
        continue
    rows = []
    for f in sorted(os.listdir(d)):
        if not f.endswith(".bddl"):
            continue
        txt = open(os.path.join(d, f)).read()
        m = re.search(r"\(:goal(.*)\)\s*\)\s*$", txt, re.S)
        goal = m.group(1) if m else ""
        preds = re.findall(r"\((\w+)\s", goal)
        preds = [p.lower() for p in preds if p.lower() not in ("and", "or", "not")]
        scene = re.search(r"\(:problem\s+(\S+)", txt)
        rows.append((f, sorted(set(preds))))
    cnt = collections.Counter()
    cat = collections.Counter()
    for f, ps in rows:
        for p in ps:
            cnt[p] += 1
        s = set(ps)
        nonpp = s - {"on", "in"}
        if not nonpp:
            cat["pick-place only (On/In)"] += 1
        else:
            cat["needs: " + "+".join(sorted(nonpp))] += 1
    out[suite] = {"n": len(rows), "pred_counts": dict(cnt.most_common()), "categories": dict(cat.most_common())}
print(json.dumps(out, indent=1))
