import json, sys
def keys(o, prefix="", depth=0, maxd=3, out=None):
    if out is None: out = []
    if isinstance(o, dict):
        for k, v in o.items():
            t = type(v).__name__
            out.append(f"{'  '*depth}{prefix}{k}: {t}" + (f" = {json.dumps(v)[:100]}" if not isinstance(v,(dict,list)) else (f" len={len(v)}" )))
            if depth < maxd and isinstance(v, dict):
                keys(v, "", depth+1, maxd, out)
            if depth < maxd and isinstance(v, list) and v and isinstance(v[0], dict):
                out.append(f"{'  '*(depth+1)}[0]:")
                keys(v[0], "", depth+2, maxd, out)
    return out
path = sys.argv[1]
idx = int(sys.argv[2]) if len(sys.argv) > 2 else 0
with open(path) as f:
    for i, line in enumerate(f):
        if i == idx:
            print("\n".join(keys(json.loads(line), maxd=int(sys.argv[3]) if len(sys.argv)>3 else 2)))
            break
