"""Figures for the cross-object results: corrected error per object and run (zero-shot and few-shot), and the few-shot curves.
Usage: pilot/run.sh python scripts/plot_transfer.py --report ../outputs/pilot/amodal_transfer_report.json --out ../outputs/pilot/amodal_figs"""
from __future__ import annotations
import argparse, json, os
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

RUNS = ["x_none", "x_priv", "x_binned_frozen", "x_global_frozen", "x_param_frozen", "x_binned_online", "x_param_online"]
LABELS = {"x_none": "none (k=0)", "x_priv": "privileged constant", "x_binned_frozen": "binned, frozen", "x_global_frozen": "global, frozen", "x_param_frozen": "param line, frozen",
          "x_binned_online": "binned, learning on", "x_param_online": "param line, learning on"}
COLORS = {"x_none": "k", "x_priv": "gray", "x_binned_frozen": "C0", "x_global_frozen": "C3", "x_param_frozen": "C2", "x_binned_online": "C9", "x_param_online": "C8"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--report", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    rep = json.load(open(a.report)); objs = list(rep["objects"])
    fig, ax = plt.subplots(figsize=(9, 4.2))
    w = 0.11
    for i, run in enumerate(RUNS):
        vals = [(rep["objects"][o]["runs"].get(run) or {}).get("median_err") for o in objs]
        ax.bar(np.arange(len(objs)) + (i - 3) * w, [np.nan if v is None else v * 1000 for v in vals], w, color=COLORS[run], label=LABELS[run])
    for j, o in enumerate(objs):
        m = rep["objects"][o]["margin"] * 1000
        ax.plot([j - 0.45, j + 0.45], [m, m], color="k", lw=0.8, ls=":")
    ax.set_xticks(range(len(objs))); ax.set_xticklabels([f"{o}\nhd {rep['objects'][o]['hd_median']:.2f}, truth k {rep['objects'][o]['truth_k']['median']:.2f}" for o in objs], fontsize=8)
    ax.set_ylabel("corrected error, median mm (intended grasps)"); ax.set_ylim(0, 25); ax.legend(fontsize=7, ncol=2)
    ax.set_title("Zero-shot and few-shot corrected error per held-out object (dotted: the object's margin)")
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "fig_x1_zero_shot_errors.png"), dpi=150)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    for ax, run in zip(axes, ("x_binned_online", "x_param_online")):
        for o in objs:
            c = rep["fewshot"].get(run, {}).get(o, {}).get("curve", [])
            xs = [b["bucket"] for b in c]; ys = [np.nan if b["median_err"] is None else b["median_err"] * 1000 for b in c]
            ax.plot(range(len(xs)), ys, marker="o", label=o)
        ax.set_xticks(range(5)); ax.set_xticklabels(["0", "1-5", "6-10", "11-20", "21+"]); ax.set_xlabel("observations in the object's shape bin before the grasp")
        ax.set_ylabel("corrected error, median mm"); ax.set_title(LABELS[run]); ax.legend(fontsize=7); ax.set_ylim(0, 15)
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "fig_x2_fewshot.png"), dpi=150)
    print("figures written to", a.out)


if __name__ == "__main__":
    main()
