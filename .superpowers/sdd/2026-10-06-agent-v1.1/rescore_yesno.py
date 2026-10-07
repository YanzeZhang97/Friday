"""Offline re-scoring of the wrist yes/no weight, and the paired comparison of two runs (v1.1 workspace; reads run tables only, writes nothing under outputs/).

Usage, through pilot/run.sh from the repository root (absolute run directories):
  pilot/run.sh python <this file> rescore --b2 DIR [--b2rep DIR] [--b0 DIR] [--b1 DIR] [--weights 0.0,0.5] [--out FILE.json]
  pilot/run.sh python <this file> compare DIR_A DIR_B          (A minus B, paired on (layout_id, k, plan), cluster bootstrap by parent layout)

The re-scoring is the v1 results document's (Section 7, item 2): every B2 step whose agent outcome is its final verdict's outcome is rebuilt from the
logged evidence with cap_pilot.agent.verify.verdict_from at the given wrist weight, with the loop's raised-threshold rule (an ActRaised success whose
identity weight is below 0.9 is ambiguous). Plan success is then read two ways: (a) an ambiguous step fails its plan; (b) the driver's rule: an
ambiguous preparation step (call 0 of a prep_o1 / prep_o2 plan) fails the plan, an ambiguous last call leaves the simulator's success standing.
At weight 0.0 every logged outcome must be reproduced (reported as `mismatches`)."""
from __future__ import annotations
import argparse, json
import pandas as pd
from cap_pilot import agent_stats as S
from cap_pilot.agent import verify as V

EP = ["layout_id", "k", "plan"]


def rescore_steps(run: dict, weight: float) -> pd.DataFrame:
    V.WEIGHTS["vlm_yesno_wrist"] = float(weight)
    rows, left_out = [], {"no_verdict": 0, "outcome_not_verdict": 0}
    for r in run["steps"].to_dict("records"):
        v = r.get("verdict")
        if not isinstance(v, dict):
            left_out["no_verdict"] += 1; continue
        if r["outcome_agent"] != v.get("outcome"):
            left_out["outcome_not_verdict"] += 1; continue
        vd = V.verdict_from([V.Evidence(e["kind"], dict(e.get("payload") or {})) for e in v["evidence"]], "placed")
        if bool(r.get("raised")) and vd.outcome == "success" and vd.identity_weight < 0.9:
            vd.outcome = "ambiguous"
        rows.append({"call_id": r["call_id"], "layout_id": r["layout_id"], "k": int(r["k"]), "plan": r["plan"], "call_index": int(r["call_index"]),
                     "logged": r["outcome_agent"], "rescored": vd.outcome, "prep": (r["plan"] != "direct" and int(r["call_index"]) == 0)})
    df = pd.DataFrame(rows); df.attrs["left_out"] = left_out
    return df


def plans_under_reading(run: dict, df: pd.DataFrame, reading: str) -> tuple:
    turned = df[(df["rescored"] == "ambiguous") & (df["logged"] != "ambiguous")]
    bad = turned if reading == "a" else turned[turned["prep"]]
    keys = set(zip(bad["layout_id"], bad["k"].astype(int), bad["plan"]))
    pe = run["plans_eval"].copy()
    hit = [(l, int(k), p) in keys for l, k, p in zip(pe["layout_id"], pe["k"], pe["plan"])]
    lost = int(sum(1 for h, s in zip(hit, pe["success"]) if h and bool(s)))
    pe["success"] = [False if h else bool(s) for h, s in zip(hit, pe["success"])]
    out = dict(run); out["plans_eval"] = pe
    counts = {"steps_turned_ambiguous": int(len(turned)), "turned_preparation": int(turned["prep"].sum()), "turned_last_call": int((~turned["prep"]).sum()),
              "plans_with_a_turned_step": int(len(set(zip(turned["layout_id"], turned["k"].astype(int), turned["plan"])))), "plans_losing_success": lost}
    return out, counts


def r3(d):
    if isinstance(d, dict): return {k: r3(v) for k, v in d.items()}
    if isinstance(d, list): return [r3(v) for v in d]
    return round(d, 3) if isinstance(d, float) else d


def rescore(a):
    b2 = S.load_run(a.b2); refs = {n: S.load_run(getattr(a, n)) for n in ("b0", "b1", "b2rep") if getattr(a, n)}
    rep = {"b2": a.b2, "refs": {n: getattr(a, n) for n in refs}, "as_run": {"success": S.success_by_plan(b2["plans_eval"])}, "weights": {}}
    for n in ("b0", "b1"):
        if n in refs: rep["as_run"][f"b2_minus_{n}"] = S.paired_diff(b2, refs[n])
    if "b2rep" in refs: rep["as_run"]["delta"] = S.noise_floor(b2, refs["b2rep"])
    for w in a.weights:
        df = rescore_steps(b2, w)
        entry = {"steps_rescored": int(len(df)), "left_out": df.attrs["left_out"], "mismatches_with_logged": int((df["logged"] != df["rescored"]).sum()), "readings": {}}
        dfrep = rescore_steps(refs["b2rep"], w) if "b2rep" in refs else None
        for reading in ("a", "b"):
            mod, counts = plans_under_reading(b2, df, reading)
            e = {"counts": counts, "success": S.success_by_plan(mod["plans_eval"])}
            for n in ("b0", "b1"):
                if n in refs: e[f"b2_minus_{n}"] = S.paired_diff(mod, refs[n])
            if dfrep is not None:
                modrep, _ = plans_under_reading(refs["b2rep"], dfrep, reading); e["delta"] = S.noise_floor(mod, modrep)
            entry["readings"][reading] = e
        rep["weights"][str(w)] = entry
    rep = r3(rep)
    print(json.dumps(rep, indent=1))
    if a.out:
        json.dump(rep, open(a.out, "w"), indent=1)


def compare(a):
    A, B = S.load_run(a.dir_a), S.load_run(a.dir_b)
    rep = r3({"a": a.dir_a, "b": a.dir_b, "success_a": S.success_by_plan(A["plans_eval"]), "success_b": S.success_by_plan(B["plans_eval"]), "a_minus_b": S.paired_diff(A, B)})
    print(json.dumps(rep, indent=1))


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("rescore"); p.add_argument("--b2", required=True); p.add_argument("--b2rep"); p.add_argument("--b0"); p.add_argument("--b1")
    p.add_argument("--weights", type=lambda s: [float(x) for x in s.split(",")], default=[0.0, 0.5]); p.add_argument("--out"); p.set_defaults(f=rescore)
    c = sub.add_parser("compare"); c.add_argument("dir_a"); c.add_argument("dir_b"); c.set_defaults(f=compare)
    a = ap.parse_args(); a.f(a)


if __name__ == "__main__":
    main()
