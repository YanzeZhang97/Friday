"""Programs where the name `env` is loaded outside an attribute chain ending in task_language (read-only)."""
import ast, hashlib, os, sys, collections
root = sys.argv[1]; seen = set(); n_tl = 0; odd = []
for dp, dn, fn in os.walk(root):
    if "site-packages" in dp or ".venv" in dp or "code.py" not in fn: continue
    src = open(os.path.join(dp, "code.py"), encoding="utf-8", errors="replace").read()
    h = hashlib.sha1(src.encode()).hexdigest()[:12]
    if h in seen: continue
    seen.add(h); tree = ast.parse(src)
    parents = {}
    for p in ast.walk(tree):
        for c in ast.iter_child_nodes(p): parents[c] = p
    uses = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == "env" and isinstance(node.ctx, ast.Load):
            top = node
            while isinstance(parents.get(top), ast.Attribute): top = parents[top]
            seg = ast.get_source_segment(src, top) or ""
            uses.append(seg)
    if uses:
        if all(u.endswith("task_language") for u in uses): n_tl += 1
        else: odd.append((h, [u for u in uses if not u.endswith("task_language")][:3]))
print("unique", len(seen), "programs whose env uses are all *.task_language:", n_tl, "others:", len(odd))
for h, u in odd[:10]: print(h, u)
