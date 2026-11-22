"""Agent A, 2026-11-20: is the collision model of the working tree that of commit 733450f (framework 0.19.1)? Reads only.

usage: collision_model_fixed.py REPO COMMIT
Compares, between the commit and the working tree: the file of the service (whole), and in the client's file every
function, class and constant that decides what the planner is asked about a carried or absent thing and how its answer
is read (by the source text of each definition). Prints one line each and exits 1 when one differs.
"""
import ast, hashlib, subprocess, sys
repo, commit = sys.argv[1], sys.argv[2]
def old(path): return subprocess.run(["git", "-C", repo, "show", f"{commit}:{path}"], capture_output=True, check=True).stdout.decode()
def new(path): return open(f"{repo}/{path}", encoding="utf-8").read()
sha = lambda text: hashlib.sha256(text.encode()).hexdigest()
ok = True
service = "friday_agent/src/friday_agent/motion_service.py"
same = old(service) == new(service)
ok &= same
print(f"{'same     ' if same else 'DIFFERENT'} {service} (whole file) {sha(new(service))[:16]}")
client = "friday_agent/src/friday_agent/motion.py"
def parts(text):
    tree, out = ast.parse(text), {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            out[node.name] = ast.get_source_segment(text, node)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    out[target.id] = ast.get_source_segment(text, node)
    return out
a, b = parts(old(client)), parts(new(client))
names = ["CARRIED_SLOTS", "MAX_THINGS", "RADIUS_M", "MAX_LENGTH_M", "MAX_REACH_M", "ABSENT_MARGIN_M", "STATUSES", "SHAPES", "_FIELDS",
         "Thing", "_point", "things_of", "cover", "inside", "without", "_refusal_body", "verdict", "_EmptyScene"]
for name in names:
    same = a.get(name) is not None and a.get(name) == b.get(name)
    ok &= same
    print(f"{'same     ' if same else 'DIFFERENT'} motion.{name} {sha(b.get(name) or '')[:16]}")
changed = sorted(name for name in set(a) | set(b) if a.get(name) != b.get(name))
print("definitions of the client's file that differ:", changed)
# inside MotionProvider: every method but __init__ (one attribute added) is compared by its source
def methods(text):
    tree = ast.parse(text)
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "MotionProvider")
    return {node.name: ast.get_source_segment(text, node) for node in cls.body if isinstance(node, ast.FunctionDef)}
ma, mb = methods(old(client)), methods(new(client))
for name in sorted(set(ma) | set(mb)):
    same = ma.get(name) == mb.get(name)
    print(f"{'same     ' if same else 'different'} MotionProvider.{name}")
    if name != "__init__":
        ok &= same
sys.exit(0 if ok else 1)
