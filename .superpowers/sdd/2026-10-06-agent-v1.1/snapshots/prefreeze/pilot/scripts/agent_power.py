"""Power estimate for gate E-1 (spec 9.6): from the exploratory pair of regime G (scene 2, 432 paired plans), the standard deviation of paired plan
differences and the cluster-bootstrap half-width; scaled to the agent runs' pair counts for k perturbations in both scenes.
Usage: pilot/run.sh python scripts/agent_power.py [--text ../outputs/pilot/x_text_binned_frozen/plans.jsonl --point ../outputs/pilot/x_point2x_binned_frozen/plans.jsonl]"""
from __future__ import annotations
import argparse, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.perception_stats import cluster_bootstrap_mean  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot")
LAYOUTS = {"scene1": 112, "scene2": 48}          # transfer_v2 and transfer_scene2
PLANS_PER_STATE = 3


def _plans(path):
    rows = [json.loads(l) for l in open(path) if l.strip()]
    return pd.DataFrame([r for r in rows if not r.get("invalid")])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default=os.path.join(OUT, "x_text_binned_frozen", "plans.jsonl")); ap.add_argument("--point", default=os.path.join(OUT, "x_point2x_binned_frozen", "plans.jsonl"))
    a = ap.parse_args()
    t, p = _plans(a.text), _plans(a.point)
    key = ["layout_id", "k", "plan"]
    m = p[key + ["parent_id", "success"]].merge(t[key + ["success"]], on=key, suffixes=("_p", "_t"))
    d = m["success_p"].astype(float) - m["success_t"].astype(float)
    mean, lo, hi = cluster_bootstrap_mean(d.to_numpy(), m["parent_id"].to_numpy(), 2000, 0)
    half = (hi - lo) / 2; n_pairs = len(m); n_clusters = m["parent_id"].nunique()
    rep = {"source": {"text": a.text, "point": a.point, "n_pairs": int(n_pairs), "n_clusters": int(n_clusters), "mean_diff": float(mean), "ci": [float(lo), float(hi)], "sd_diff": float(d.std())},
           "scenes": {}}
    for scene, n_lay in LAYOUTS.items():
        rows = {}
        for k in (3, 4, 5, 6):
            pairs = n_lay * k * PLANS_PER_STATE
            half_k = half * np.sqrt(n_pairs / pairs)
            rows[k] = {"n_pairs": pairs, "ci_half_width": float(half_k), "min_effect_for_delta": {str(dl): float(half_k + dl) for dl in (0.02, 0.03)}}
        rep["scenes"][scene] = rows
    json.dump(rep, open(os.path.join(OUT, "agent_power.json"), "w"), indent=1)
    L = ["# Power estimate for E-1 (from the regime-G exploratory pair)", "", f"Paired plans {n_pairs} in {n_clusters} parent clusters; mean difference {mean:.3f} [{lo:.3f}, {hi:.3f}]; sd of differences {d.std():.3f}; half-width {half:.3f}.", "",
         "| scene | k | pairs | CI half-width | smallest effect clearing δ=0.02 | δ=0.03 |", "|---|---|---|---|---|---|"]
    for scene, rows in rep["scenes"].items():
        for k, r in rows.items():
            L.append(f"| {scene} | {k} | {r['n_pairs']} | {r['ci_half_width']:.3f} | {r['min_effect_for_delta']['0.02']:.3f} | {r['min_effect_for_delta']['0.03']:.3f} |")
    L += ["", "Reading: E-1 needs B2 - B0 to exceed the half-width plus δ. The expected effect from stage 1 is the share of plans whose target was wrong under text grounding and is right under the agent, times the success given a right target (0.84 / 0.92): "
          "scene 1 about (0.266 - 0.10) x 0.84 = 0.14 if the agent leaves 10 % of targets wrong, scene 2 about (0.294 - 0.10) x 0.92 = 0.18. Choose k so that the smallest clearing effect is below these."]
    open(os.path.join(OUT, "agent_power.md"), "w").write("\n".join(L)); print("\n".join(L))


if __name__ == "__main__":
    main()
