"""Figures for PROJECT.md (documentation only; not part of the pilot code).

Reads the published analysis reports and the evaluation-only run tables of the agent v1 evaluation and draws three PNGs next to this
script. Run with any Python 3 that has matplotlib (no simulator, no GPU, nothing under pilot/ is imported):

    python3 docs/figures/project/make_figures.py

Inputs (read only): outputs/pilot/agent_report.json (v1 final report), .superpowers/sdd/2026-10-06-agent-v1.1/interim_scene2_report.json
(v1.1 interim, scene 2 only, if present), outputs/pilot/agent_scene{1,2}_{B0,B1,B2}/plans.eval.jsonl (truth-based plan outcomes with the
layout's band label). The failure classes of fig3 are copied from docs/capability-agent-results.md Section 3 ("Where the plans fail"),
which computed them from the rows.
"""
import json, os, sys
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REPORT = os.path.join(ROOT, "outputs", "pilot", "agent_report.json")
INTERIM = os.path.join(ROOT, ".superpowers", "sdd", "2026-10-06-agent-v1.1", "interim_scene2_report.json")

# dataviz reference palette (light surface); validated with scripts/validate_palette.js on 2026-10-07
SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
SLOT = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]          # blue, orange, aqua, yellow, magenta
ARM_COLOR = {"B0": SLOT[0], "B1": SLOT[1], "B2": SLOT[2]}                 # colour follows the arm in every figure
ARM_LABEL = {"B0": "B0 文本 grounding，一次感知", "B1": "B1 混合 grounding，一次感知", "B2": "B2 完整 agent（怀疑-核对-提问）"}
SCENE_LABEL = {"scene2": "scene 2（7 个物体，432 个 episode）", "scene1": "scene 1（4 个物体，1008 个 episode）"}

plt.rcParams.update({"font.family": ["Noto Sans CJK SC", "Noto Sans CJK JP", "DejaVu Sans"], "font.size": 9,
                     "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                     "savefig.facecolor": SURFACE})


def style(ax, ymax=1.0, ylabel=None):
    ax.set_ylim(0, ymax)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    for s in ("left",):
        ax.spines[s].set_visible(False)
    if ylabel:
        ax.set_ylabel(ylabel, color=INK2)


def fig1(report, interim):
    scenes = ["scene2", "scene1"]; arms = ["B0", "B1", "B2"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3))
    for ax, (key, title, sub) in zip(axes, [("success", "每个计划的成功率（真值判定）", "point"),
                                            ("identity", "行动前目标在正确物体上的比例", "target_right_before_act")]):
        w = 0.24
        for j, arm in enumerate(arms):
            xs, ys, lo, hi = [], [], [], []
            for i, sc in enumerate(scenes):
                v = report["scenes"][sc][key][arm]
                v = v[sub] if key == "identity" else v
                xs.append(i + (j - 1) * w); ys.append(v["point"]); lo.append(v["point"] - v["ci"][0]); hi.append(v["ci"][1] - v["point"])
            ax.bar(xs, ys, width=w - 0.03, color=ARM_COLOR[arm], label=ARM_LABEL[arm], zorder=2)
            ax.errorbar(xs, ys, yerr=[lo, hi], fmt="none", ecolor=INK2, elinewidth=1, capsize=2, zorder=3)
            for x, y in zip(xs, ys):
                ax.text(x, y + 0.05, f"{y:.2f}", ha="center", va="bottom", fontsize=8, color=INK)
        if interim is not None:
            v = interim["scenes"]["scene2"][key]["B2"]; v = v[sub] if key == "identity" else v
            ax.plot([0 + w], [v["point"]], marker="D", markersize=7, markerfacecolor=SURFACE, markeredgecolor=INK, markeredgewidth=1.4, zorder=4,
                    label="v1.1 重跑中期值（仅 scene 2 的 B2）")
            ax.text(0 + w + 0.16, v["point"], f"v1.1\n{v['point']:.3f}", fontsize=7.5, color=INK2, va="center")
        ax.set_xticks(range(len(scenes))); ax.set_xticklabels([SCENE_LABEL[s] for s in scenes])
        ax.set_title(title, color=INK, fontsize=10, loc="left")
        style(ax, 1.12)
    axes[0].legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(0, -0.12), ncol=2)
    fig.suptitle("agent v1（2026-10-06 定稿，模块版本 2c806d6c08e6）：三条臂在两个场景的成功率与目标正确率，误差线为 95% 置信区间（按父布局 cluster bootstrap）",
                 fontsize=9, color=INK2, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.02, 1, 0.95))
    fig.savefig(os.path.join(HERE, "fig1_success_identity.png"), dpi=150)
    plt.close(fig)


def band_rates():
    out = {}
    for sc in ("scene2", "scene1"):
        for arm in ("B0", "B1", "B2"):
            path = os.path.join(ROOT, "outputs", "pilot", f"agent_{sc}_{arm}", "plans.eval.jsonl")
            agg = defaultdict(lambda: [0, 0])
            with open(path) as f:
                for line in f:
                    r = json.loads(line)
                    agg[r["band"]][0] += 1 if r["success"] else 0; agg[r["band"]][1] += 1
            out[(sc, arm)] = dict(agg)
    return out


def fig2(rates):
    bands = ["blocked", "tight", "near", "free"]
    band_label = {"blocked": "blocked\n（邻居挡住抓取）", "tight": "tight", "near": "near", "free": "free\n（周围空旷）"}
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3), sharey=True)
    for ax, sc in zip(axes, ["scene2", "scene1"]):
        w = 0.24
        for j, arm in enumerate(["B0", "B1", "B2"]):
            xs = [i + (j - 1) * w for i in range(len(bands))]
            ys = [rates[(sc, arm)].get(b, [0, 0])[0] / max(1, rates[(sc, arm)].get(b, [0, 0])[1]) for b in bands]
            ax.bar(xs, ys, width=w - 0.03, color=ARM_COLOR[arm], label=ARM_LABEL[arm], zorder=2)
            for x, y in zip(xs, ys):
                ax.text(x, y + 0.02, f"{y:.2f}", ha="center", va="bottom", fontsize=7.5, color=INK)
        ns = [rates[(sc, "B2")].get(b, [0, 0])[1] for b in bands]
        ax.set_xticks(range(len(bands))); ax.set_xticklabels([f"{band_label[b]}\nn = {n}" for b, n in zip(bands, ns)])
        ax.set_title(SCENE_LABEL[sc], color=INK, fontsize=10, loc="left")
        style(ax, 1.12)
    axes[0].set_ylabel("每个计划的成功率", color=INK2)
    axes[0].legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(0, -0.2), ncol=3)
    fig.suptitle("agent v1 按布局难度带的成功率（带标签来自布局生成器，仅用于评测；n 为该带的 episode 数）", fontsize=9, color=INK2, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.02, 1, 0.95))
    fig.savefig(os.path.join(HERE, "fig2_band_success.png"), dpi=150)
    plt.close(fig)


def fig3():
    # docs/capability-agent-results.md, Section 3, table "Where the plans fail" (B2 rows; computed there from the rows)
    classes = ["错目标（抓了别的物体）", "未行动即停止（弃权/不可行）", "结果不明（ActRaised 后无法确认）", "仅副作用违规", "物理失败，目标正确（多为抓取规划）"]
    data = {"scene2": [13, 14, 6, 0, 39], "scene1": [9, 46, 18, 1, 256]}
    fig, ax = plt.subplots(figsize=(11, 2.9))
    ys = [1, 0]
    for y, sc in zip(ys, ["scene2", "scene1"]):
        left = 0; total = sum(data[sc])
        for c, color, n in zip(classes, SLOT, data[sc]):
            share = n / total
            ax.barh(y, share, left=left, color=color, height=0.5, label=c if y == 1 else None, zorder=2, edgecolor=SURFACE, linewidth=1.5)
            if share > 0.04:
                ax.text(left + share / 2, y, f"{n}", ha="center", va="center", fontsize=8, color=INK)
            left += share
        ax.text(1.01, y, f"失败 {total} / 全部 {432 if sc == 'scene2' else 1008}", va="center", fontsize=8, color=INK2)
    ax.set_yticks(ys); ax.set_yticklabels(["scene 2", "scene 1"])
    ax.set_xlim(0, 1); ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0]); ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.xaxis.grid(True, color=GRID, linewidth=0.8); ax.set_axisbelow(True); ax.tick_params(length=0)
    ax.spines["left"].set_visible(False)
    ax.legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(0, -0.25), ncol=3)
    fig.suptitle("agent v1 B2 失败计划的构成（按 docs/capability-agent-results.md 第 3 节的分类顺序，首个匹配的类别计入）", fontsize=9, color=INK2, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.02, 1, 0.9))
    fig.savefig(os.path.join(HERE, "fig3_failure_classes.png"), dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    report = json.load(open(REPORT))
    interim = json.load(open(INTERIM)) if os.path.exists(INTERIM) else None
    fig1(report, interim)
    rates = band_rates()
    for (sc, arm), agg in sorted(rates.items()):
        print(sc, arm, {b: f"{v[0]}/{v[1]}={v[0]/v[1]:.3f}" for b, v in sorted(agg.items())})
    fig2(rates)
    fig3()
    print("written:", sorted(f for f in os.listdir(HERE) if f.endswith(".png")))
