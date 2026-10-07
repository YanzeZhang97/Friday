"""Figures for the amodal-corrector results: learning curves (gain per window), k trajectories, residual distributions.
Usage: pilot/run.sh python scripts/plot_online.py --report ../outputs/pilot/amodal_report.json --out ../outputs/pilot/amodal_figs"""
from __future__ import annotations
import argparse, json, os, sys
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.amodal_stats import load_learning, load_estimates, with_tags, k_trajectory  # noqa: E402

COLORS = {"o_binned_s0": "C0", "o_binned_s1": "C0", "o_binned_s2": "C0", "o_global_s0": "C3", "o_param_s0": "C2", "o_bandit_s0": "C1", "o_bandit_s1": "C1"}
STYLES = {"o_binned_s1": "--", "o_binned_s2": ":", "o_bandit_s1": "--"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--report", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    rep = json.load(open(a.report)); root = os.path.dirname(os.path.abspath(a.report)); runs = list(rep["runs"])
    # 1. gain per window
    fig, ax = plt.subplots(figsize=(7, 4))
    for n in runs:
        w = rep["runs"][n]["windows"]; x = [(q["window"][0] + q["window"][1]) / 2 for q in w]; y = [q["gain"] if q["gain"] is not None else np.nan for q in w]
        ax.plot(x, y, marker="o", color=COLORS.get(n, "k"), ls=STYLES.get(n, "-"), label=n)
    ax.axhline(0, color="k", lw=1); ax.axhline(1, color="gray", lw=1, ls="--")
    ax.text(2, 0.03, "none (k = 0)", fontsize=8); ax.text(2, 1.03, "privileged constant", fontsize=8, color="gray")
    ax.set_xlabel("state index along the run's order (windows of 56 states)"); ax.set_ylabel("fraction of the privileged gain recovered")
    ax.set_ylim(-0.3, 1.5); ax.legend(fontsize=7, ncol=2); ax.set_title("Learning curves: success gain per window (paired with none and priv)")
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "fig_o1_learning_curves.png"), dpi=150)
    # 2. k trajectories (cans' key)
    fig, ax = plt.subplots(figsize=(7, 4)); kt = rep["truth_k"]["can"]["median"]
    for n in runs:
        learn = load_learning(os.path.join(root, n)); key = ("all",) if n.startswith("o_global") else ("medium", "low")
        traj = k_trajectory(learn, key)
        if traj:
            ax.plot([t[0] for t in traj], [t[1] for t in traj], color=COLORS.get(n, "k"), ls=STYLES.get(n, "-"), label=n + (" (best arm)" if "bandit" in n else ""))
    ax.axhline(kt, color="k", lw=1, ls="--"); ax.text(5, kt + 0.01, f"truth k (cans) = {kt:.3f}", fontsize=8); ax.axhspan(kt - 0.05, kt + 0.05, color="gray", alpha=0.15)
    ax.set_xscale("log"); ax.set_xlabel("observations in the cans' key (log)"); ax.set_ylabel("k"); ax.set_ylim(-0.05, 0.5)
    ax.legend(fontsize=7); ax.set_title("Coefficient of the cans' shape bin over the sequence")
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "fig_o2_k_trajectories.png"), dpi=150)
    # 3. residual distributions
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    for ax, objs, slack, title in ((axes[0], ["alphabet_soup_1", "tomato_sauce_1"], 4.25, "cans (grasp closed on the intended can)"), (axes[1], ["cream_cheese_1"], 9.25, "cream cheese box")):
        for n in ["o_none_s0", "o_priv_s0"] + runs:
            d = os.path.join(root, n)
            if not os.path.exists(os.path.join(d, "perception.jsonl")):
                continue
            learn = with_tags(load_learning(d)); est = load_estimates(d)
            good = learn[learn["intended_object"].fillna(False).astype(bool) & learn["obj"].isin(objs)]
            pairs = set(zip(good["tag"], good["obj"]))
            e = est[est["obj"].isin(objs) & est["err_norm"].notna()]; e = e[[(t, o) in pairs for t, o in zip(e["tag"], e["obj"])]]
            v = np.clip(e["err_norm"].values * 1000, 0, 30)
            ax.hist(v, bins=np.arange(0, 31, 1), histtype="step", lw=1.3, density=True, color={"o_none_s0": "k", "o_priv_s0": "gray"}.get(n, COLORS.get(n, "k")), ls=STYLES.get(n, "-"), label=n)
        ax.axvline(slack, color="k", lw=0.8, ls=":"); ax.text(slack + 0.3, ax.get_ylim()[1] * 0.9, "half slack", fontsize=8)
        ax.set_xlabel("corrected error of the estimate, mm (clipped at 30)"); ax.set_title(title); ax.legend(fontsize=6)
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "fig_o3_residuals.png"), dpi=150)
    print("figures written to", a.out)


if __name__ == "__main__":
    main()
