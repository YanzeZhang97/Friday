import json, sys, hashlib, os
from collections import Counter
def walk(a, b, path, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b: out[path + "." + k + " (missing one side)"] += 1
            else: walk(a[k], b[k], path + "." + k, out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b): out[path + "[] (length)"] += 1
        for x, y in zip(a, b): walk(x, y, path + "[]", out)
    else:
        if a != b: out[path] += 1
def cmp_json(fa, fb):
    out = Counter(); walk(json.load(open(fa)), json.load(open(fb)), "", out); return out
def cmp_jsonl(fa, fb):
    out = Counter(); la = open(fa).read().splitlines(); lb = open(fb).read().splitlines()
    if len(la) != len(lb): out["(line count %d vs %d)" % (len(la), len(lb))] += 1
    for x, y in zip(la, lb):
        if x != y: walk(json.loads(x), json.loads(y), "", out)
    return out
def md5dir(d):
    h = {}
    for root, _, files in os.walk(d):
        for f in files:
            p = os.path.join(root, f); h[os.path.relpath(p, d)] = hashlib.md5(open(p, "rb").read()).hexdigest()
    return h
A, B = sys.argv[1], sys.argv[2]
print("== %s vs %s ==" % (os.path.basename(A), os.path.basename(B)))
for f in ["meta.json", "order.json", "store/capability.json", "store/corrector.json", "store/meta.json"] + [x for x in ["store/knowledge_scene1.json", "store/knowledge_scene2.json"] if os.path.exists(os.path.join(A, x))]:
    if os.path.exists(os.path.join(A, f)) and os.path.exists(os.path.join(B, f)):
        d = cmp_json(os.path.join(A, f), os.path.join(B, f)); print(f, "->", dict(d) if d else "identical")
    else: print(f, "-> missing on a side")
for f in ["steps.jsonl", "plans.jsonl", "steps.eval.jsonl", "plans.eval.jsonl", "calls.eval.jsonl", "store/cases.jsonl"]:
    if os.path.exists(os.path.join(A, f)) and os.path.exists(os.path.join(B, f)):
        d = cmp_jsonl(os.path.join(A, f), os.path.join(B, f)); print(f, "->", dict(d) if d else "identical")
    else: print(f, "-> missing on a side")
ia, ib = md5dir(os.path.join(A, "images")), md5dir(os.path.join(B, "images"))
same = sum(1 for k in ia if k in ib and ia[k] == ib[k]); print("images: %d vs %d files, %d identical, %d differ, %d only-one-side" % (len(ia), len(ib), same, sum(1 for k in ia if k in ib and ia[k] != ib[k]), len(set(ia) ^ set(ib))))
