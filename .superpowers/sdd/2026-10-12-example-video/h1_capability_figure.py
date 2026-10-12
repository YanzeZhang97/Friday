"""Slide figure for the H1 transfer pilot's capability predictor C (user's request 2026-10-12): the learned map from cheap geometric features to the
success probability of the fixed pick-and-place executor, shown on the held-out layout families. Re-fits C exactly as scripts/analyze.py does
(same run, band relabel, stratified split, feature set 'cheap') and reproduces the reported numbers; CPU only, seconds.
Panels: (A) what the model reads (feature importances); (B) calibration on the 480 held-out calls (Brier); (C) the capability map: predicted
P(direct success) along the best clearance of the fixed grasp candidates, held-out direct calls overlaid; (D) predicted versus realised effect of
preparing first on the 192 paired (state, relocation) pairs.  Run:  pilot/run.sh python <this file> [--lang en|zh]"""
import os, sys, json
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np
import pandas as pd
ROOT = "/data/home/yanzezhang/Documents/RoboticAgent/Friday"
sys.path.insert(0, f"{ROOT}/pilot/scripts"); sys.path.insert(0, f"{ROOT}/pilot")
from cap_pilot.methods import load_run, build_call_table, plan_scores_table, fit_C, brier, pearson, rank_corr, feat_cols
from cap_pilot.features import FEATURE_KEYS
from analyze import score_C, block
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RUN = f"{ROOT}/outputs/pilot/transfer_v2"
OUT = f"{ROOT}/outputs/pilot/example_027B2_video"
FEAT_LABEL = {"en": {"obj_hx": "object half-length", "obj_hy": "object half-width", "obj_h": "object height", "obj_r": "distance from base", "obj_theta": "bearing from base",
                     "obj_reach_margin": "reach margin", "dest_is_basket": "destination is the basket", "dest_dist": "distance to destination", "dest_heading": "heading to destination",
                     "n_neighbors_10cm": "neighbours within 10 cm", "best_clr": "best grasp clearance", "second_clr": "second-best grasp clearance", "n_clear_cands": "clear grasp candidates",
                     "best_hand_clr": "best hand clearance", "nearest_neighbor_dist": "nearest-neighbour distance", "nearest_neighbor_height": "nearest-neighbour height", "corridor_max_height": "tallest object in the corridor"},
              "zh": {"obj_hx": "物体半长", "obj_hy": "物体半宽", "obj_h": "物体高度", "obj_r": "到底座距离", "obj_theta": "相对底座方位角", "obj_reach_margin": "工作空间余量",
                     "dest_is_basket": "目的地是篮子", "dest_dist": "到目的地距离", "dest_heading": "到目的地方向", "n_neighbors_10cm": "10 cm 内邻居数", "best_clr": "最佳抓取间隙",
                     "second_clr": "次佳抓取间隙", "n_clear_cands": "可用抓取候选数", "best_hand_clr": "最佳手部间隙", "nearest_neighbor_dist": "最近邻居距离",
                     "nearest_neighbor_height": "最近邻居高度", "corridor_max_height": "走廊最高物体"}}
T = {"en": {"A": "A  What the model reads: 17 analytic geometry features (importance)", "B": "B  Calibration on the 480 held-out calls (16 unseen layout families)",
            "C": "C  The capability map: P(direct pick-and-place succeeds) vs the best grasp clearance", "D": "D  Benefit of moving a neighbour first: predicted vs realised (192 pairs)",
            "pred": "predicted probability", "real": "realised success rate", "n": "n = {n}", "brier": "Brier {b:.3f} (base-rate variance {v:.3f})",
            "clr": "best clearance of the fixed grasp candidates (mm)", "p": "predicted P(success)", "succ": "held-out direct call succeeded", "fail": "held-out direct call failed",
            "curve": "model, other features at the held-out median", "dpred": "predicted  P(success | prepare first) − P(success | direct)", "dreal": "realised difference (0/1 outcomes)",
            "corr": "Pearson {p:.3f}, Spearman {s:.3f}", "title": "Capability as a learned map: cheap geometry → success probability of one fixed skill (pick-and-place with a fixed executor).\n"
            "Gradient-boosted trees, depth 3, isotonic calibration; trained on 24 layout families (≈700 calls), tested on 16 unseen families. Known geometry, no perception. Pilot H1, 2026-09."},
     "zh": {"A": "A  模型读什么：17 个解析几何特征（重要性）", "B": "B  留出集校准：480 次调用，16 个没见过的布局家族",
            "C": "C  能力地图：直接抓放成功率对最佳抓取间隙", "D": "D  先挪邻居的收益：预测对实际，192 对",
            "pred": "预测概率", "real": "实际成功率", "n": "n = {n}", "brier": "Brier {b:.3f}（基率方差 {v:.3f}）",
            "clr": "固定抓取候选的最佳间隙 (mm)", "p": "预测成功率", "succ": "留出集直接调用成功", "fail": "留出集直接调用失败",
            "curve": "模型曲线，其余特征取留出集中位数", "dpred": "预测：P(先挪再抓) − P(直接抓)", "dreal": "实际差值（0/1 结果）",
            "corr": "Pearson {p:.3f}，Spearman {s:.3f}", "title": "能力作为一张学出来的地图：廉价几何 → 一个固定技能（固定执行器的抓放）的成功概率。\n"
            "梯度提升树，深度 3，等渗校准；24 个布局家族约 700 次调用训练，16 个没见过的家族测试。已知几何，不经感知。H1 试验，2026-09。"}}


def main():
    lang = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "en"
    L, FL = T[lang], FEAT_LABEL[lang]
    if lang == "zh":
        from matplotlib import font_manager
        for f in ("Noto Sans CJK SC", "Noto Sans CJK JP", "Noto Serif CJK SC", "Noto Serif CJK JP", "WenQuanYi Zen Hei"):
            if any(f == x.name for x in font_manager.fontManager.ttflist):
                plt.rcParams["font.family"] = f; break
        plt.rcParams["axes.unicode_minus"] = False
    run = load_run(RUN)
    rl = json.load(open(f"{RUN}/band_relabel.json"))
    for df in (run.calls, run.plans):
        df["band"] = df["layout_id"].map(lambda l: rl.get(l, {}).get("band")).fillna(df["band"])
        df["clearance"] = df["layout_id"].map(lambda l: rl.get(l, {}).get("clearance")).fillna(df["clearance"])
    for r in run.rollouts + run.features:
        if r["layout_id"] in rl:
            r["band"] = rl[r["layout_id"]]["band"]; r["clearance"] = rl[r["layout_id"]]["clearance"]
    splits = json.load(open(f"{RUN}/splits_stratified.json")); train, val, test = splits["train"], splits["val"], splits["test"]
    calls = build_call_table(run); table = plan_scores_table(run); plans = run.plans
    C = fit_C(calls, train, val, "cheap")
    cols = feat_cols(calls, "cheap")
    ct = calls[calls["parent_id"].isin(test)]
    p_all = C.p(ct[cols]); y_all = ct["success"].values.astype(float)
    b_all = brier(p_all, y_all); var = float(np.var(y_all))
    # effect pairs, as analyze.py
    test_states = table[table["parent_id"].isin(test)]; plans_test = plans[plans["parent_id"].isin(test)]
    sC = score_C(C, test_states); idx = plans_test.set_index(["layout_id", "k", "plan"])
    pred_d, real_d = [], []
    for key, s in sC.items():
        if "direct" not in s or (key[0], key[1], "direct") not in idx.index:
            continue
        yD = float(bool(idx.loc[(key[0], key[1], "direct")]["success"]))
        for pl in ("prep_o1", "prep_o2"):
            if pl in s and (key[0], key[1], pl) in idx.index:
                yP = float(bool(idx.loc[(key[0], key[1], pl)]["success"])); pred_d.append(s[pl][0] - s["direct"][0]); real_d.append(yP - yD)
    pr, sp = pearson(pred_d, real_d), rank_corr(pred_d, real_d)
    print(f"reproduced: Brier all {b_all:.4f} (var {var:.3f}), n={len(ct)}; effect n={len(pred_d)} pearson {pr:.4f} spearman {sp:.4f}")
    # ---- figure
    fig, axes = plt.subplots(2, 2, figsize=(20, 12.5), dpi=100)
    # A importances
    ax = axes[0, 0]; imp = C.clf.gb.feature_importances_ if hasattr(C.clf, "gb") else None
    if imp is None:
        for attr in ("model", "clf", "est", "gb_"):
            m = getattr(C.clf, attr, None)
            if m is not None and hasattr(m, "feature_importances_"):
                imp = m.feature_importances_; break
    names = [c.replace("cheap__", "") for c in C.clf.cols]
    order = np.argsort(imp)[::-1]
    ax.barh([FL.get(names[i], names[i]) for i in order][::-1], imp[order][::-1], color="#3b8bff")
    ax.set_title(L["A"], loc="left", fontsize=13); ax.set_xlabel("importance"); ax.grid(axis="x", alpha=0.3)
    # B calibration
    ax = axes[0, 1]; bins = np.linspace(0, 1, 11); mids, rates, ns = [], [], []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (p_all >= lo) & (p_all < hi) if hi < 1 else (p_all >= lo) & (p_all <= hi)
        if m.sum():
            mids.append(p_all[m].mean()); rates.append(y_all[m].mean()); ns.append(int(m.sum()))
    ax.plot([0, 1], [0, 1], "--", color="gray", lw=1); ax.scatter(mids, rates, s=[30 + 3 * n for n in ns], color="#ff8c1a", zorder=5, edgecolor="black")
    for x, y, n in zip(mids, rates, ns):
        ax.text(x, y + 0.04, str(n), ha="center", fontsize=9, color="#555555")
    ax.set_xlim(-0.02, 1.02); ax.set_ylim(-0.02, 1.08); ax.set_xlabel(L["pred"]); ax.set_ylabel(L["real"]); ax.grid(alpha=0.3)
    ax.set_title(L["B"], loc="left", fontsize=13); ax.text(0.03, 0.92, L["brier"].format(b=b_all, v=var) + "\n" + L["n"].format(n=len(ct)), transform=ax.transAxes, fontsize=12, va="top", bbox=dict(fc="white", ec="#cccccc"))
    # C capability map along best_clr
    ax = axes[1, 0]; dt = ct[ct["call_type"] == "direct_target"]
    med = dt[cols].median(); grid = np.linspace(dt["cheap__best_clr"].min(), dt["cheap__best_clr"].max(), 200)
    Xg = pd.DataFrame([med.values] * len(grid), columns=cols); Xg["cheap__best_clr"] = grid
    ax.plot(1000 * grid, C.p(Xg), color="#3b8bff", lw=2.5, label=L["curve"])
    pd_ = C.p(dt[cols]); ok = dt["success"].values.astype(bool)
    ax.scatter(1000 * dt["cheap__best_clr"][ok], pd_[ok], marker="o", color="#2ecc71", edgecolor="black", s=46, label=L["succ"], zorder=5)
    ax.scatter(1000 * dt["cheap__best_clr"][~ok], pd_[~ok], marker="x", color="#c0392b", s=60, lw=2, label=L["fail"], zorder=6)
    ax.set_xlabel(L["clr"]); ax.set_ylabel(L["p"]); ax.set_ylim(-0.03, 1.05); ax.grid(alpha=0.3); ax.legend(loc="lower right", fontsize=10.5); ax.set_title(L["C"], loc="left", fontsize=13)
    # D effect scatter
    ax = axes[1, 1]; pred_d, real_d = np.array(pred_d), np.array(real_d)
    jit = np.random.default_rng(0).normal(0, 0.012, len(real_d))
    ax.scatter(pred_d, real_d + jit, color="#8e5bd9", alpha=0.65, s=38, edgecolor="black", lw=0.4)
    ax.plot([-1, 1], [-1, 1], "--", color="gray", lw=1); ax.set_xlim(-0.6, 1.05); ax.set_ylim(-0.6, 1.1)
    ax.set_xlabel(L["dpred"]); ax.set_ylabel(L["dreal"]); ax.grid(alpha=0.3); ax.set_title(L["D"], loc="left", fontsize=13)
    ax.text(0.03, 0.92, L["corr"].format(p=pr, s=sp) + "\n" + L["n"].format(n=len(pred_d)), transform=ax.transAxes, fontsize=12, va="top", bbox=dict(fc="white", ec="#cccccc"))
    fig.suptitle(L["title"], fontsize=13.5, x=0.01, ha="left")
    fig.subplots_adjust(left=0.13, right=0.98, top=0.89, bottom=0.06, wspace=0.26, hspace=0.3)
    for ext in ("png", "svg"):
        fig.savefig(f"{OUT}/h1_capability_{lang}.{ext}")
    print("saved", f"{OUT}/h1_capability_{lang}.png")


if __name__ == "__main__":
    main()
