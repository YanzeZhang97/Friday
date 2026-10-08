# Rough per-file split (lines) from E's manual reading: generic / seam (needs change at a defined seam) / specific (task/executor-bound).
# Line ranges cited in r1_E.md. This is an estimate for discussion, not a measurement.
rows = {
 "agent/belief.py":      (190, 13, 25),
 "agent/capability.py":  (66, 25, 0),
 "agent/decide.py":      (45, 50, 24),
 "agent/routines.py":    (300, 55, 103),
 "agent/verify.py":      (57, 20, 0),
 "agent/knowledge.py":   (65, 15, 9),
 "agent/persist.py":     (91, 10, 0),
 "agent/loop.py":        (170, 110, 79),
 "agent/oracle_user.py": (30, 9, 0),
 "agent/marked.py":      (99, 4, 0),
 "agent/priors.py":      (55, 0, 18),
 "primitive.py":         (100, 0, 486),
 "planner.py":           (165, 4, 0),
 "kinematics.py":        (85, 0, 14),
 "collision.py":         (165, 22, 0),
 "scene.py":             (200, 20, 64),
}
import os
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot"
tot = [0, 0, 0]; n_lines = 0
for f, (g, s, sp) in rows.items():
    n = sum(1 for _ in open(os.path.join(base, f)))
    n_lines += n
    assert abs(g + s + sp - n) <= 2, (f, g + s + sp, n)
    tot = [tot[0] + g, tot[1] + s, tot[2] + sp]
T = sum(tot)
print(f"files={len(rows)} lines={n_lines} generic={tot[0]} ({tot[0]/T:.0%}) seam={tot[1]} ({tot[1]/T:.0%}) specific={tot[2]} ({tot[2]/T:.0%})")
agent = {k: v for k, v in rows.items() if k.startswith("agent/")}
ta = [sum(v[i] for v in agent.values()) for i in range(3)]; TA = sum(ta)
print(f"agent/ only: lines={TA} generic={ta[0]/TA:.0%} seam={ta[1]/TA:.0%} specific={ta[2]/TA:.0%}")
