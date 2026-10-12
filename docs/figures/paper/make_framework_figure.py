"""Figure 1 candidate: the agent framework (what exists in v1.2 in solid boxes, what is planned in dashed ones).
Usage: pilot/run.sh python ../docs/figures/paper/make_framework_figure.py  -> docs/figures/paper/agent_framework.{png,svg,pdf}"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

HERE = os.path.dirname(os.path.abspath(__file__))
C = {"B": "#d9822b", "T": "#2b7bd9", "E": "#3aa655", "P": "#8e5bd9", "loop": "#f3f3f3", "edge": "#444444", "comp": "#e8e8e8", "learn": "#fff3d6", "human": "#ffe9e9"}

fig, ax = plt.subplots(figsize=(16, 9), dpi=200)
ax.set_xlim(0, 100); ax.set_ylim(0, 60); ax.axis("off")


def box(x, y, w, h, title, body="", fc="white", ec=C["edge"], ls="-", lw=1.4, tfs=11, bfs=8.6, tcolor="black", r=0.8):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw, ls=ls))
    ax.text(x + w / 2, y + h - 1.6, title, ha="center", va="top", fontsize=tfs, fontweight="bold", color=tcolor, wrap=True)
    if body:
        ax.text(x + w / 2, y + h - 4.0, body, ha="center", va="top", fontsize=bfs, color="#222222", linespacing=1.25, wrap=True)


def arrow(p, q, text="", color=C["edge"], ls="-", lw=1.5, rad=0.0, tpos=0.5, toff=(0, 0.9), fs=8.2, style="-|>", shrinkA=2):
    a = FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=14, lw=lw, color=color, ls=ls, connectionstyle=f"arc3,rad={rad}", shrinkA=shrinkA, shrinkB=2)
    ax.add_patch(a)
    if text:
        mx, my = p[0] + (q[0] - p[0]) * tpos + toff[0], p[1] + (q[1] - p[1]) * tpos + toff[1]
        ax.text(mx, my, text, ha="center", va="center", fontsize=fs, color=color, bbox=dict(fc="white", ec="none", pad=0.6))


# ---------------------------------------------------------------- title
ax.text(50, 59.0, "A household manipulation agent whose memory is typed by what invalidates it", ha="center", va="center", fontsize=15, fontweight="bold")
ax.text(50, 57.3, "harness proposes (later)  ·  TAMP computes  ·  memory calibrates        solid: implemented (v1.2)    dashed: planned (v1.3 kitchen slots, v2)",
        ha="center", va="center", fontsize=9.5, color="#333333")

# ---------------------------------------------------------------- the closed loop (left two thirds)
ax.add_patch(FancyBboxPatch((1.5, 16.5), 63.5, 34.0, boxstyle="round,pad=0,rounding_size=1.2", fc=C["loop"], ec="#bbbbbb", lw=1.0))
ax.text(3.0, 49.4, "the closed loop, one task step", fontsize=9.5, color="#555555", style="italic", va="center")

box(3, 37, 17, 10, "Perceive", "two home cameras;\nSAM3 masks, Molmo points;\none vote per image;\npose + amodal correction")
box(24, 37, 17, 10, "Belief", "candidates, votes, witnesses;\nstatus: confirmed · contested ·\nunverified · absent\n(v1.3: relational facts, freshness)")
box(45, 37, 18, 10, "Decide  (rule D15)", "success first, then fewer questions,\nthen less time;  options:\nact · verify marked · change view · ask")
box(45, 20.5, 18, 10, "Plan & execute  (TAMP side)", "feasibility, collisions, blockers\ncomputed, never learned;  skills:\ngrasp · place · relocate · (v1.3) open /\nclose drawers;  recovery handlers", bfs=8.2)
box(24, 20.5, 17, 10, "Verdict, no labels", "physical outcome + witness\nagreement → success / failure /\nambiguous;  truth never enters")
box(3, 20.5, 17, 10, "Consolidate", "Beta counts per condition key;\nstamps on every entry;\ntentative → solid → retired")

# loop arrows
arrow((20, 42), (24, 42))
arrow((41, 42), (45, 42))
arrow((54, 37), (54, 30.5), "act / plan", tpos=0.5, toff=(3.6, 0))
arrow((45, 25.5), (41, 25.5))
arrow((24, 25.5), (20, 25.5))
arrow((50, 37.0), (31, 32.5), "look again / check", rad=-0.25, tpos=0.6, toff=(-1.5, 1.6), ls="--")
arrow((11.5, 30.5), (11.5, 37), "updated entries\nand knowledge", tpos=0.5, toff=(6.6, 0), fs=7.8)

# consolidate -> memory, routed under the boxes
ax.plot([11.5, 11.5, 60], [20.5, 14.2, 14.2], color=C["edge"], lw=1.3)
arrow((60, 14.2), (66.5, 14.2), lw=1.3, shrinkA=0)
ax.text(38, 15.3, "entries updated under the current stamps", ha="center", va="center", fontsize=7.8, color=C["edge"])

# task giver (human) and the planned proposer
box(3, 51.0, 17, 4.4, "Task giver (human)", fc=C["human"], tfs=10)
arrow((20, 53.2), (46.5, 47.3), "which one?  →  answer (30 s charged)", rad=0.12, tpos=0.42, toff=(0, 2.0), color="#b03030")
box(45, 50.6, 18, 5.4, "LLM proposer  (v2)", fc="white", ls="--", tfs=9.5, ec="#777777", tcolor="#555555")
ax.text(54, 52.3, "proposes decompositions and skills;\nverified by the same verdicts", ha="center", va="center", fontsize=7.2, color="#555555", linespacing=1.15)
arrow((54, 50.6), (54, 47.0), "", ls="--", color="#777777")

# ---------------------------------------------------------------- memory (right third)
ax.add_patch(FancyBboxPatch((66.5, 12.5), 32, 39.5, boxstyle="round,pad=0,rounding_size=1.2", fc="white", ec="#888888", lw=1.2))
ax.text(82.5, 50.4, "Memory, typed by what invalidates it", ha="center", va="center", fontsize=12, fontweight="bold")

card = dict(tfs=10, bfs=7.7, lw=1.8)
box(68, 36, 14.3, 12.5, "B  body capability", "success after the planner's\ncheck passes; cost per\nphase; handler success\n\ninvalidated by: arm, gripper,\ncontroller, executor version", ec=C["B"], tcolor=C["B"], **card)
box(84, 36, 14.3, 12.5, "T  tool reliability", "grounding right-rate per\nname and condition; check\nand source reliabilities\n\ninvalidated by: perception\nmodel, camera set, prompts", ec=C["T"], tcolor=C["T"], **card)
box(68, 22.5, 14.3, 12.5, "E  environment", "name bindings, distinctness\nfacts, appearance exemplars\n(v2: locations, volatility)\n\ninvalidated by: the home", ec=C["E"], tcolor=C["E"], **card)
box(84, 22.5, 14.3, 12.5, "P  task memory", "plan fragments with guards\n(defined, not yet learned;\nthe authored decomposition\nis executor vocabulary)\n\ninvalidated by: task family", ec=C["P"], tcolor=C["P"], ls="--", **card)
ax.text(82.5, 19.8, "entry = Beta(α, β) under a condition key\n+ stamps {body, tool, env, family, privileges}", ha="center", va="center", fontsize=8.0, linespacing=1.2)
ax.text(82.5, 16.2, "read rule: all stamps match → use · own stamp differs → ignore\notherwise weak prior (n → 2)", ha="center", va="center", fontsize=8.0, color="#333333", linespacing=1.2)

# memory -> decide
arrow((66.5, 42), (63, 42), lw=1.5)
ax.text(64.75, 44.0, "predictions", ha="center", va="center", fontsize=7.4, color=C["edge"], bbox=dict(fc="white", ec="none", pad=0.3))

# ---------------------------------------------------------------- bottom band: computed vs learned, invalidation
box(1.5, 2, 31, 10.5, "Computed, never learned", "plan feasibility and collisions in the belief world;\nwhich neighbour blocks which approach; nominal edits;\nthe planner's conclusions become keys of B entries", fc=C["comp"], tfs=10.5, bfs=8.4)
box(34, 2, 31, 10.5, "Learned, without labels", "the residual: success after the check passes; how often\neach check and grounding is right; costs per phase; this\nhome's bindings and exemplars; which recovery worked", fc=C["learn"], tfs=10.5, bfs=8.4)
box(66.5, 2, 32, 8.5, "Invalidation instead of forgetting by age", "a swapped component changes one stamp; only the entries\nthat depend on it are dropped or weakened, the rest is kept",
    fc="white", tfs=10, bfs=8.2, ec="#888888")

for ext in ("png", "svg", "pdf"):
    fig.savefig(os.path.join(HERE, f"agent_framework.{ext}"), bbox_inches="tight", facecolor="white")
print("written", HERE)
