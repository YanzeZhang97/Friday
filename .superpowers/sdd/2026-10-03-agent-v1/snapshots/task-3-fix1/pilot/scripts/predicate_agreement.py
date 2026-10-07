"""Agreement of the exact-geometry predicate evaluator with the planner rollout R and with executed outcomes, on the
logged pre-call states and nominal states of a finished run; killer-set distribution and helper prediction.
Usage: pilot/run.sh python scripts/predicate_agreement.py --out ../outputs/pilot/transfer_v2"""
from __future__ import annotations
import argparse, json, os, sys, time
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
import numpy as np  # noqa: E402
from cap_pilot.scene import Scene, WorldState  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.collision import KinematicWorld  # noqa: E402
from cap_pilot.planner import Planner  # noqa: E402
from cap_pilot.primitive import Primitive, PrimitiveParams, P_REGION, G_BASKET  # noqa: E402
from cap_pilot.predicates import PredicateEvaluator  # noqa: E402
from cap_pilot.methods import load_run  # noqa: E402
from cap_pilot.layouts import load  # noqa: E402


def state_from(pre_poses: dict, q) -> WorldState:
    return WorldState({n: (np.array(v[0]), np.array(v[1])) for n, v in pre_poses.items()}, np.array(q))


def classify_R_detail(detail: str) -> str:
    d = detail or ""
    for key in ("no_pregrasp", "cartesian_collision", "cartesian_ik", "cartesian_jump", "rrt_fail", "goal_in_collision", "no_ik", "lowering", "budget"):
        if key in d:
            return key
    return "other"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); a = ap.parse_args()
    out = os.path.abspath(a.out)
    run = load_run(out)
    lays = {l.layout_id: l for l in load(os.path.join(out, "layouts.json"))}
    s = Scene(); k = Kin(s.base_pos); w = KinematicWorld(s, k); pl = Planner(k, w); P = Primitive(s, k, w, pl, PrimitiveParams())
    E = PredicateEvaluator(s, k, P)
    dest_of = lambda n: G_BASKET if n == "G" else P_REGION
    # ---------------------------------------------------------------- per-call agreement
    rows = []; walls = []; t0 = time.time()
    for _, c in run.calls.iterrows():
        st = state_from(c["pre_poses"], c["pre_q"])
        e = E.evaluate(st, c["obj"], dest_of(c["dest"]))
        walls.append(e.wall)
        R = c["rollout"]
        rows.append({"call_id": c["call_id"], "obj": c["obj"], "dest": c["dest"], "plan": c["plan"], "band": c.get("band"),
                     "E_grasp": bool(e.alive), "E_transport": bool(e.transport_ok), "E_feasible": e.feasible, "E_best_margin": e.best_margin,
                     "E_n_alive": len(e.alive), "E_killer_types": sorted({t for cc in e.candidates if not cc.alive for t, _ in cc.killers}),
                     "R_grasp": bool(R.get("grasp_ok")), "R_transport": bool(R.get("transport_ok")), "R_all": bool(R.get("all_ok")),
                     "R_detail": classify_R_detail(R.get("detail", "")), "executed": bool(c["success"]), "failure_stage": c["failure_stage"]})
    n = len(rows)
    agree_all = sum(r["E_feasible"] == r["R_all"] for r in rows)
    agree_exec = sum(r["E_feasible"] == r["executed"] for r in rows)
    agree_grasp = sum(r["E_grasp"] == r["R_grasp"] for r in rows)
    both_grasp = [r for r in rows if r["E_grasp"] and r["R_grasp"]]
    agree_transport = sum(r["E_transport"] == r["R_transport"] for r in both_grasp)
    conf = Counter((r["E_feasible"], r["R_all"]) for r in rows)
    e_yes_r_no = Counter(r["R_detail"] for r in rows if r["E_feasible"] and not r["R_all"])
    e_no_r_yes = Counter(tuple(r["E_killer_types"]) for r in rows if not r["E_feasible"] and r["R_all"])
    e_no_r_yes_transport = sum(1 for r in rows if r["E_grasp"] and not r["E_transport"] and r["R_all"])
    by_type = {}
    for typ in ("cream_cheese_1->G", "alphabet_soup_1->P", "tomato_sauce_1->P", "alphabet_soup_1->G", "cream_cheese_1->P"):
        sel = [r for r in rows if f"{r['obj']}->{r['dest']}" == typ]
        if sel:
            by_type[typ] = {"n": len(sel), "agree_R": sum(r["E_feasible"] == r["R_all"] for r in sel) / len(sel)}
    # ---------------------------------------------------------------- nominal states
    nom_rows = []
    ridx = run.rollout_index()
    direct0 = {(c["layout_id"], c["k"]): c for _, c in run.calls.iterrows() if c["plan"] == "direct" and c["call_index"] == 0}
    for (lid, kk), R in ridx.items():
        c0 = direct0.get((lid, kk))
        if c0 is None:
            continue
        st0 = state_from(c0["pre_poses"], c0["pre_q"]); L = lays[lid]
        for j, plan in ((0, "prep_o1"), (1, "prep_o2")):
            O = L.neighbors[j]
            edited = P.nominal_state(st0, O, P_REGION)
            e = E.evaluate(edited, L.target, G_BASKET)
            Rn = R[plan]["nominal_target"]
            nom_rows.append({"layout_id": lid, "k": kk, "plan": plan, "E_feasible": e.feasible, "R_all": bool(Rn.get("all_ok")), "R_detail": classify_R_detail(Rn.get("detail", ""))})
    nom_agree = sum(r["E_feasible"] == r["R_all"] for r in nom_rows)
    nom_conf = Counter((r["E_feasible"], r["R_all"]) for r in nom_rows)
    # ---------------------------------------------------------------- killer distribution and helper prediction on initial states
    plans = run.plans
    piv = plans.pivot_table(index=["layout_id", "k"], columns="plan", values="success", aggfunc="first")
    diag_rows = []; t1 = time.time()
    for (lid, kk), c0 in direct0.items():
        L = lays[lid]
        st0 = state_from(c0["pre_poses"], c0["pre_q"])
        d = E.diagnose(st0, L.target, G_BASKET, L.neighbors)
        outcomes = piv.loc[(lid, kk)] if (lid, kk) in piv.index else None
        observed_helpers = []
        if outcomes is not None and not bool(outcomes["direct"]):
            observed_helpers = [L.neighbors[j] for j, pl in ((0, "prep_o1"), (1, "prep_o2")) if bool(outcomes.get(pl, False))]
        diag_rows.append({"layout_id": lid, "k": kk, "role_set": L.role_set, "band": L.band, "situation": d["situation"], "alive": d["alive"],
                          "best_margin": d["best_margin"], "killers": {str(i): v for i, v in d["killers"].items()}, "helpers": d["helpers"],
                          "direct_executed": None if outcomes is None else bool(outcomes["direct"]), "observed_helpers": observed_helpers})
    t_diag = time.time() - t1
    situations = Counter(r["situation"] for r in diag_rows)
    killer_types = Counter(t for r in diag_rows for ks in r["killers"].values() for t, _ in ks)
    n_alive_hist = Counter(len(r["alive"]) for r in diag_rows)
    fails = [r for r in diag_rows if r["direct_executed"] is False]
    helper_eval = {"n_direct_failed": len(fails),
                   "situation_of_failed": dict(Counter(r["situation"] for r in fails)),
                   "exact_match": sum(sorted(r["helpers"]) == sorted(r["observed_helpers"]) for r in fails),
                   "predicted_subset_of_observed": sum(1 for r in fails if r["helpers"] and set(r["helpers"]) <= set(r["observed_helpers"])),
                   "observed_none_predicted_none": sum(1 for r in fails if not r["helpers"] and not r["observed_helpers"]),
                   "precision": None, "recall": None}
    tp = sum(len(set(r["helpers"]) & set(r["observed_helpers"])) for r in fails)
    fp = sum(len(set(r["helpers"]) - set(r["observed_helpers"])) for r in fails)
    fn = sum(len(set(r["observed_helpers"]) - set(r["helpers"])) for r in fails)
    helper_eval["precision"] = tp / (tp + fp) if tp + fp else None; helper_eval["recall"] = tp / (tp + fn) if tp + fn else None
    succ_states = [r for r in diag_rows if r["direct_executed"] is True]
    false_alarm = sum(1 for r in succ_states if r["situation"] not in ("capable", "boundary"))
    res = {"n_calls": n, "agreement_with_R": agree_all / n, "agreement_with_execution": agree_exec / n, "grasp_stage_agreement": agree_grasp / n,
           "transport_stage_agreement_given_both_grasp": (agree_transport / len(both_grasp)) if both_grasp else None,
           "confusion_E_vs_R": {f"E={a},R={b}": v for (a, b), v in conf.items()},
           "E_feasible_R_fail_by_R_reason": dict(e_yes_r_no), "E_infeasible_R_ok_by_killer_types": {",".join(k_) or "transport": v for k_, v in e_no_r_yes.items()},
           "E_infeasible_R_ok_transport_only": e_no_r_yes_transport, "by_call_type": by_type,
           "nominal": {"n": len(nom_rows), "agreement_with_R": (nom_agree / len(nom_rows)) if nom_rows else None, "confusion": {f"E={a},R={b}": v for (a, b), v in nom_conf.items()},
                       "E_feasible_R_fail_by_reason": dict(Counter(r["R_detail"] for r in nom_rows if r["E_feasible"] and not r["R_all"]))},
           "timing": {"mean_ms_per_evaluate": 1000 * float(np.mean(walls)), "max_ms": 1000 * float(np.max(walls)), "distance_queries": E.n_dist,
                      "mean_ms_per_diagnose": 1000 * t_diag / max(1, len(diag_rows))},
           "initial_states": {"n": len(diag_rows), "situations": dict(situations), "killer_types_over_dead_candidates": dict(killer_types),
                              "n_alive_candidates_hist": {str(k_): v for k_, v in sorted(n_alive_hist.items())},
                              "false_alarms_on_direct_successes": f"{false_alarm}/{len(succ_states)}", "helper_prediction_on_direct_failures": helper_eval}}
    with open(os.path.join(out, "predicate_agreement.json"), "w") as f:
        json.dump({"summary": res, "calls": rows, "nominal": nom_rows, "diagnoses": diag_rows}, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    L = ["# Predicate evaluator versus planner rollout", "",
         f"- attempted calls: {n}; agreement with R (all stages): {res['agreement_with_R']:.4f}; with executed outcome: {res['agreement_with_execution']:.4f}",
         f"- grasp-stage agreement: {res['grasp_stage_agreement']:.4f}; transport-stage agreement given both grasp ok: {res['transport_stage_agreement_given_both_grasp']}",
         f"- confusion (evaluator feasible, R feasible): {res['confusion_E_vs_R']}",
         f"- evaluator feasible but R failed, by R's reason: {res['E_feasible_R_fail_by_R_reason']}",
         f"- evaluator infeasible but R ok, by killer types: {res['E_infeasible_R_ok_by_killer_types']} (transport-only: {res['E_infeasible_R_ok_transport_only']})",
         f"- by call type: {res['by_call_type']}",
         f"- nominal post-relocation states: {res['nominal']}",
         f"- timing: {res['timing']}",
         "", "## Killer sets on the 336 initial states (direct target)", "",
         f"- situations: {res['initial_states']['situations']}", f"- alive-candidate histogram: {res['initial_states']['n_alive_candidates_hist']}",
         f"- killer types over dead candidates: {res['initial_states']['killer_types_over_dead_candidates']}",
         f"- false alarms (situation not capable/boundary although direct succeeded): {res['initial_states']['false_alarms_on_direct_successes']}",
         f"- helper prediction on executed direct failures: {res['initial_states']['helper_prediction_on_direct_failures']}"]
    md = "\n".join(L) + "\n"
    with open(os.path.join(out, "predicate_agreement.md"), "w") as f:
        f.write(md)
    print(md)
    s.close()


if __name__ == "__main__":
    main()
