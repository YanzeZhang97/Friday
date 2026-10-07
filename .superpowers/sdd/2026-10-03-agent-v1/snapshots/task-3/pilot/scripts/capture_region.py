"""Post-hoc capture-region analysis (results document Section 4): grasp+lift success against the planning offset along the actual
closing axis, pooled over the named runs. Recipe: offset = |(plan_xy - true_pre_xy) . u_final| with u_final the closing axis logged
by the slowed closing; non-gross = |plan_xy - true_pre_xy| < 30 mm; grasp+lift = the grasp_exec and lift stages both ok.
Usage: pilot/run.sh python scripts/capture_region.py --runs o_none_s0,o_priv_s0,o_binned_s0,o_binned_s1,o_binned_s2,o_global_s0 --out ../outputs/pilot/capture_region.json"""
from __future__ import annotations
import argparse, json, os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BINS = [0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 25, 30]


def rows_of(run_dir: str, run: str) -> list:
    out = []
    for line in open(os.path.join(run_dir, "calls.jsonl")):
        c = json.loads(line); ct = c.get("contact")
        if not ct or ct.get("u_xy") is None or c.get("plan_poses") is None:
            continue
        u = np.array(ct["u_xy"]); obj = c["obj"]
        d = np.array(c["plan_poses"][obj][0][:2]) - np.array(c["pre_poses"][obj][0][:2])
        stages = {s["name"]: s["ok"] for s in c["stages"]}
        out.append({"run": run, "obj": obj, "off_u": abs(float(d @ u)) * 1000, "off_perp": abs(float(d[0] * -u[1] + d[1] * u[0])) * 1000, "off_norm": float(np.linalg.norm(d)) * 1000,
                    "grasped": bool(stages.get("grasp_exec", False) and stages.get("lift", False))})
    return out


def table(df: pd.DataFrame, col: str, min_count: int = 5) -> dict:
    df = df.assign(bin=pd.cut(df[col], BINS, right=False))
    out = {}
    for obj, g in df.groupby("obj"):
        t = g.groupby("bin", observed=True)["grasped"].agg(["mean", "count"])
        out[obj] = {f"{int(b.left)}-{int(b.right)}": {"rate": float(r["mean"]), "n": int(r["count"])} for b, r in t.iterrows() if r["count"] >= min_count}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.join(HERE, "..", "..", "outputs", "pilot"))
    ap.add_argument("--runs", default="o_none_s0,o_priv_s0,o_binned_s0,o_binned_s1,o_binned_s2,o_global_s0"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    df = pd.DataFrame([r for run in a.runs.split(",") for r in rows_of(os.path.join(a.root, run), run)])
    df = df[df["off_norm"] < 30]
    rep = {"runs": a.runs.split(","), "n_rows": int(len(df)), "along_closing_axis": table(df, "off_u"), "perpendicular": table(df[df["obj"] != "cream_cheese_1"], "off_perp"),
           "cheese_offsets_along_axis_mm": {run: {"median": float(g["off_u"].median()), "max": float(g["off_u"].max()), "n": int(len(g)), "grasped": float(g["grasped"].mean())}
                                            for run, g in df[df["obj"] == "cream_cheese_1"].groupby("run")}}
    json.dump(rep, open(a.out, "w"), indent=1)
    for obj, t in rep["along_closing_axis"].items():
        print(obj, {k: (round(v["rate"], 2), v["n"]) for k, v in t.items()})
    print("cheese offsets along the axis by run:", {k: (round(v["median"], 1), round(v["max"], 1), v["n"], round(v["grasped"], 3)) for k, v in rep["cheese_offsets_along_axis_mm"].items()})


if __name__ == "__main__":
    main()
