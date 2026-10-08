"""Per unique ASPIRE program: comparisons against numeric literals (in-code thresholds/guards), raise/RuntimeError sites (program-declared failures),
loops, and checks that read robot state (gripper fraction / cartesian pos) after a motion. Read-only. Usage: python3 -I thresholds.py <root>"""
import ast, hashlib, os, sys, statistics as st
root = sys.argv[1]; seen = set(); rows = []
for dp, dn, fn in os.walk(root):
    if "site-packages" in dp or ".venv" in dp or "code.py" not in fn:
        continue
    src = open(os.path.join(dp, "code.py"), encoding="utf-8", errors="replace").read()
    h = hashlib.sha1(src.encode()).hexdigest()[:12]
    if h in seen: continue
    seen.add(h); tree = ast.parse(src)
    cmp_lit = 0; raises = 0; loops = 0; reads_state = 0; ifs = 0
    for n in ast.walk(tree):
        if isinstance(n, ast.Compare):
            ops = [n.left] + list(n.comparators)
            if any(isinstance(o, ast.Constant) and isinstance(o.value, (int, float)) and not isinstance(o.value, bool) for o in ops):
                cmp_lit += 1
        elif isinstance(n, ast.Raise): raises += 1
        elif isinstance(n, (ast.For, ast.While)): loops += 1
        elif isinstance(n, ast.If): ifs += 1
        elif isinstance(n, ast.Subscript):
            s = ast.get_source_segment(src, n) or ""
            if "robot_cartesian_pos" in s or "robot_joint_pos" in s: reads_state += 1
    rows.append((cmp_lit, raises, loops, ifs, reads_state))
def med(i): return st.median([r[i] for r in rows])
print("unique programs", len(rows))
print("median comparisons with numeric literals (in-code thresholds):", med(0), " p90:", sorted(r[0] for r in rows)[int(.9*(len(rows)-1))])
print("median raise sites (program-declared failures):", med(1))
print("median loops:", med(2), " median ifs:", med(3))
print("programs reading robot_cartesian_pos/joint_pos (proprioceptive checks):", sum(1 for r in rows if r[4] > 0), "of", len(rows))
