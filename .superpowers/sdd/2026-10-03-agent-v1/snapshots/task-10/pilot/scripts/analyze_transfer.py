"""Cross-object report (design Section 4).
Usage: pilot/run.sh python scripts/analyze_transfer.py --runs x_binned_frozen,x_global_frozen,x_param_frozen,x_binned_online,x_param_online --out ../outputs/pilot/amodal_transfer_report"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd  # noqa: E402
from cap_pilot.methods import load_run  # noqa: E402
from cap_pilot.layouts import load_specs, spec  # noqa: E402
from cap_pilot.scenecfg import SCENE2  # noqa: E402
from cap_pilot.amodal_stats import load_learning, load_estimates, signal_accuracy, identity_rate, no_contact_rate, truth_k_by_object  # noqa: E402
from cap_pilot.transfer_stats import (margin_of, object_table, gain, paired_success, paired_err_diff, fewshot_curve, after_observations, param_prediction, verdicts,  # noqa: E402
                                      render_markdown, HELD_OUT, TALL)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot"))
    ap.add_argument("--runs", required=True); ap.add_argument("--none", default="x_none"); ap.add_argument("--priv", default="x_priv"); ap.add_argument("--out", required=True)
    ap.add_argument("--param-state", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot", "o_param_s0", "corrector_state.json"))
    a = ap.parse_args(); P = lambda n: os.path.join(a.root, n)
    load_specs(SCENE2)
    load = lambda n: (load_run(P(n)), load_learning(P(n)), load_estimates(P(n)))
    none, priv = load(a.none), load(a.priv)
    runs = {a.none: none, a.priv: priv}
    for n in a.runs.split(","):
        runs[n] = load(n)
    n_states = int(none[0].plans["state_index"].max()) + 1
    est_none, learn_none = none[2], none[1]
    tk = truth_k_by_object(est_none)
    pstate = json.load(open(a.param_state)) if os.path.exists(a.param_state) else {}
    rep = {"n_states": n_states, "param_line": {"a_b": pstate.get("param")}, "objects": {}, "fewshot": {}, "signal": {}}
    for obj in HELD_OUT:
        margin = margin_of(spec(obj), obj in SCENE2.box_like)
        hd = tk.get(obj, {}).get("hd_median")
        table = object_table(runs, obj, margin)
        for name, r in table.items():
            r["gain"] = gain(r["success"], table[a.none]["success"], table[a.priv]["success"])
            r["success_vs_none"] = paired_success(none[0].calls, runs[name][0].calls, obj) if name != a.none else None
        pairs = {}
        for key, (ra, rb) in {"param_vs_binned": ("x_binned_frozen", "x_param_frozen"), "global_vs_binned": ("x_binned_frozen", "x_global_frozen"), "param_vs_global": ("x_global_frozen", "x_param_frozen")}.items():
            if ra in runs and rb in runs:
                pairs[key] = paired_err_diff(runs[ra], runs[rb], obj)
        rep["objects"][obj] = {"margin": margin, "hd_median": hd, "truth_k": tk.get(obj), "k_pred": (param_prediction(pstate, hd) if hd is not None and pstate else None),
                               "tall": obj in TALL, "runs": table, "pairs": pairs}
        sig = learn_none[learn_none["obj"] == obj] if len(learn_none) else learn_none
        rep["signal"][obj] = {"accuracy": signal_accuracy(sig), "identity_rate": identity_rate(sig), "no_contact_rate": no_contact_rate(sig),
                              "reasons": (sig["reason"].value_counts().to_dict() if len(sig) else {})}
    for name in runs:
        if "online" not in name:
            continue
        rep["fewshot"][name] = {}
        for obj in TALL + ("butter_1",):
            key = ("flat", "low") if obj == "butter_1" else ("tall", "low")
            curve = fewshot_curve(runs[name][1], runs[name][2], obj, rep["objects"][obj]["margin"])
            aft = after_observations(runs[name][1], runs[name][0].calls, runs[name][2], obj, key, n_obs=5, margin=rep["objects"][obj]["margin"])
            ids = set(aft["call_ids"])
            ps = paired_success(none[0].calls, runs[name][0].calls, obj, call_ids=ids) if ids else {"point": None}
            pp = paired_success(none[0].calls, priv[0].calls, obj, call_ids=ids) if ids else {"point": None}
            rep["fewshot"][name][obj] = {"curve": [{k: v for k, v in c.items() if k != "call_ids"} for c in curve],
                                        "after5": {"state_from": aft["state_from"], "n": aft["n_calls"], "n_intended": aft["n_intended"], "median_err": aft["median_err"], "frac_within": aft["frac_within"],
                                                   "success": aft["success"], "success_none": ps.get("success_a"), "success_priv": pp.get("success_b"),
                                                   "success_vs_none": ({k: ps[k] for k in ("point", "ci", "n")} if ps.get("point") is not None else None),
                                                   "gain": gain(aft["success"], ps.get("success_a"), pp.get("success_b")) if ps.get("point") is not None else None}}
    rep["verdicts"] = verdicts(rep)
    json.dump(rep, open(a.out + ".json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    open(a.out + ".md", "w").write(render_markdown(rep)); print(render_markdown(rep))


if __name__ == "__main__":
    main()
