import json, collections
exec(open("preq.py").read().split("def replay")[0])  # reuse pairs()
rows1 = pairs("agent11_scene1_B2"); rows2 = pairs("agent11_scene2_B2")
def tab(rows, fn):
    t = collections.defaultdict(lambda: [0, 0.0])
    for r in rows:
        k = fn(r); t[k][0] += 1; t[k][1] += r["y"]
    return t
for name, fn in [("v1 key", lambda r: r["key"].split("|")[1]), ("v1 key | gok=True", lambda r: r["key"].split("|")[1] if r["gok"] else None), ("gok", lambda r: r["gok"])]:
    t1, t2 = tab(rows1, fn), tab(rows2, fn)
    print("==", name)
    for k in sorted(set(t1) | set(t2), key=str):
        if k is None: continue
        a = t1.get(k, [0, 0]); b = t2.get(k, [0, 0])
        f = lambda v: ("%.3f (n=%d)" % (v[1] / v[0], v[0])) if v[0] else "-"
        print(f"   {str(k):40s} scene1 {f(a):18s} scene2 {f(b)}")
# cross-scene transfer: use scene-1 final table as prior for scene 2 (prequential Brier on scene 2), coarse key vs gok key
def final(rows, fn, prior=0.88, N0=10.0):
    t = {}
    for r in rows:
        k = fn(r); a, b = t.get(k, (prior * N0, (1 - prior) * N0)); t[k] = (a + r["w"] * r["y"], b + r["w"] * (1 - r["y"]))
    return t
def preq(rows, fn, init, prior=0.88, N0=10.0, cap=None):
    t = dict(init); br = 0.0
    for r in rows:
        k = fn(r); a, b = t.get(k, (prior * N0, (1 - prior) * N0))
        if cap is not None and a + b > cap: s = cap / (a + b); a, b = a * s, b * s
        p = a / (a + b); br += (p - r["y"]) ** 2; t[k] = (a + r["w"] * r["y"], b + r["w"] * (1 - r["y"]))
    return br / len(rows)
for name, fn in [("v1 key", lambda r: r["key"]), ("gok only", lambda r: r["gok"]), ("v1 key + gok", lambda r: (r["key"], r["gok"]))]:
    t1 = final(rows1, fn)
    print(f"scene2 prequential Brier, {name:14s}: fresh {preq(rows2, fn, {}):.4f}  scene1-table-as-prior {preq(rows2, fn, t1):.4f}  scene1-prior capped at n=20 {preq(rows2, fn, t1, cap=20.0):.4f}")
