"""Stage A report: pilot/run.sh python scripts/analyze_perception.py --out ../outputs/pilot/perception_a"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.perception_stats import (load_samples, summarize, self_signal_auc, occlusion_relation, closeup_comparison, cross_object_correlation,
                                        bias_r2, u_equivalence, verdicts, bias_json, render_markdown)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--n-boot", type=int, default=1000); a = ap.parse_args()
    df = load_samples(os.path.join(a.out, "perception_samples.jsonl"))
    mv = df[df["view"] == "multiview"]
    S = summarize(df, n_boot=a.n_boot); aucs = self_signal_auc(mv); occ = occlusion_relation(mv); close = closeup_comparison(df)
    rep = {"n_states": int(df.groupby(["layout_id", "k"]).ngroups), "n_rows": int(len(df)), "views": sorted(df["view"].unique().tolist()), "summary": S,
           "self_signal_auc": aucs, "self_signal_auc_by_view": {v: self_signal_auc(df[df["view"] == v]) for v in df["view"].unique()},
           "occlusion": occ, "occlusion_wrist": occlusion_relation(mv, key="wrist"), "closeup": close,
           "cross_object": cross_object_correlation(mv), "bias_r2": bias_r2(mv), "u_equivalence": u_equivalence(mv),
           "u_equivalence_by_view": {v: u_equivalence(df[df["view"] == v]) for v in df["view"].unique()}, "verdicts": verdicts(S, aucs, occ, close)}
    json.dump(rep, open(os.path.join(a.out, "perception_report.json"), "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    json.dump(bias_json(S), open(os.path.join(a.out, "bias.json"), "w"), indent=1)
    md = render_markdown(rep); open(os.path.join(a.out, "perception_report.md"), "w").write(md); print(md)


if __name__ == "__main__":
    main()
