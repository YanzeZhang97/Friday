"""D's question: which agent-computable signals predict when the belief-world grasp verdict is wrong (scene 1, direct target call).
Label (eval only): known-geometry direct outcome from H1 transfer_v2 (same initial states, grasp planning unchanged since M-v2).
Features: agent-visible step fields + planner diagnostics computed on the belief (logged today only in calls.eval stages[].detail / plan_poses)."""
import json, math, collections, re, sys
import numpy as np
base = "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot"
run = sys.argv[1] if len(sys.argv) > 1 else "agent_scene1_B2"
T = {}
for l in open(f"{base}/transfer_v2/plans.jsonl"):
    r = json.loads(l); T[(r["layout_id"], r["k"], r["plan"])] = r
C = {}
for l in open(f"{base}/{run}/calls.eval.jsonl"):
    r = json.loads(l); C[r["call_id"]] = r
def acts(s):
    return [a for a in s["actions"] if a["routine"] in ("Act", "ActRaised") and isinstance(a.get("result"), dict) and a["result"].get("acted")]
rows = []
for l in open(f"{base}/{run}/steps.jsonl"):
    s = json.loads(l)
    if s["plan"] != "direct" or s["call_index"] != 0: continue
    a = acts(s)
    if not a: continue
    gok = a[0]["result"].get("grasp_ok_leaders")
    t = T[(s["layout_id"], s["k"], "direct")]
    truth_feasible = not (t["failure_stage"] == "grasp_plan" and t["failure_call"] == 0)
    # first executed call record of this step
    cid = s["call_id"]
    c = C.get(cid) or C.get(cid + "-r")
    if c is None: continue
    det = c["stages"][0]["detail"] if c["stages"] else ""
    idx = [int(m.group(1)) / int(m.group(2)) for m in re.finditer(r"cartesian_collision@(\d+)/(\d+)", det)]
    tried = det.count("cartesian_collision") + det.count("no_pregrasp") + det.count("cartesian_jump")
    pp = c.get("plan_poses") or {}
    tgt = s["target"]
    if tgt in pp:
        txy = np.array(pp[tgt][0][:2])
        nn = min((float(np.linalg.norm(np.array(v[0][:2]) - txy)) for n, v in pp.items() if n not in (tgt, "basket_1")), default=float("nan"))
    else:
        nn = float("nan")
    g = s.get("geometry") or {}
    sh = (g.get("shape") or {})
    rows.append({"gok": gok, "y_truth_feasible": truth_feasible, "parent": s["parent_id"],
                 "clearance_bin": s["clearance_bin"], "status": s["status_home"], "n_cands": s["n_cands_home"],
                 "max_idx": max(idx) if idx else float("nan"), "mean_idx": float(np.mean(idx)) if idx else float("nan"),
                 "n_late": sum(1 for v in idx if v >= 0.75), "tried": tried, "nn_dist_belief": nn,
                 "elev": sh.get("elev_deg"), "hd": sh.get("hd"), "k_corr": ((g.get("corr_info") or {}).get("k") or 0.0),
                 "grasp_cand": a[0]["result"].get("grasp_candidate"), "n_tried_ok": det.split("tried=")[-1].count(":") if "tried=" in det else None})
def auc(pos, neg):
    pos = [p for p in pos if p == p]; neg = [q for q in neg if q == q]
    if not pos or not neg: return float("nan")
    w = 0.0
    for p in pos:
        for q in neg: w += 1.0 if p > q else (0.5 if p == q else 0.0)
    return w / (len(pos) * len(neg))
print("=====", run, "direct target calls", len(rows))
for g_val, label_name in [(False, "false refusal (belief infeasible, truth feasible)"), (True, "false accept (belief feasible, truth infeasible)")]:
    sub = [r for r in rows if r["gok"] is g_val]
    pos = [r for r in sub if r["y_truth_feasible"] != g_val]   # the error class
    neg = [r for r in sub if r["y_truth_feasible"] == g_val]
    print(f"-- gok={g_val}: n={len(sub)}, errors={len(pos)} ({label_name})")
    for f in ["max_idx", "mean_idx", "n_late", "tried", "nn_dist_belief", "elev", "hd", "k_corr", "n_cands", "n_tried_ok"]:
        a = auc([r[f] for r in pos if r[f] is not None], [r[f] for r in neg if r[f] is not None])
        if a == a: print(f"   AUC({f:15s}) = {a:.3f}   (error mean {np.nanmean([r[f] for r in pos if r[f] is not None]):.3f} vs ok mean {np.nanmean([r[f] for r in neg if r[f] is not None]):.3f})")
    for f in ["clearance_bin", "status"]:
        cc = collections.Counter((r[f], r in pos) for r in sub)
        print(f"   {f}:", {k: (cc[(k, True)], cc[(k, True)] + cc[(k, False)]) for k in sorted({r[f] for r in sub}, key=str)}, "(errors, n)")
json.dump(rows, open(f"reliab_rows_{run}.json", "w"))
