"""Which attributes of `env` / `APIS` do the unique ASPIRE programs touch? Read-only. Usage: python3 -I env_refs.py <root>"""
import ast, hashlib, os, sys, collections, re
root = sys.argv[1]
seen = {}; hits = collections.Counter(); progs_with = collections.defaultdict(set); examples = {}
for dp, dn, fn in os.walk(root):
    if "site-packages" in dp or ".venv" in dp or "code.py" not in fn:
        continue
    src = open(os.path.join(dp, "code.py"), encoding="utf-8", errors="replace").read()
    h = hashlib.sha1(src.encode()).hexdigest()[:12]
    if h in seen:
        continue
    seen[h] = dp
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            # flatten attribute chain rooted at env / APIS
            chain = []; n = node
            while isinstance(n, ast.Attribute):
                chain.append(n.attr); n = n.value
            if isinstance(n, ast.Name) and n.id in ("env", "APIS"):
                key = n.id + "." + ".".join(reversed(chain))
                hits[key] += 1; progs_with[key].add(h)
                examples.setdefault(key, (dp.split("/outputs/")[-1][:150], ast.get_source_segment(src, node)[:120]))
        elif isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id == "APIS":
            hits["APIS[...]"] += 1; progs_with["APIS[...]"].add(h)
    # bare uses like f(env) / env passed around
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == "env" and isinstance(node.ctx, ast.Load):
            progs_with["<any env load>"].add(h)
print("unique programs:", len(seen))
for k, c in hits.most_common(40):
    print(f"{c:5d} sites  {len(progs_with[k]):3d} progs  {k}   e.g. {examples.get(k, ('',''))[1]!r}")
print("programs with any load of name env:", len(progs_with["<any env load>"]))
