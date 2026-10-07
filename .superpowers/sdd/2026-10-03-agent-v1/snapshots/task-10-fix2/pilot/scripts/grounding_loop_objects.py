"""Per-object reading of a stage-2 pair (text vs point grounding, same states): where each target's estimate landed and what followed,
the geometry of the own-body estimates, which grounding each camera used, contacts off the intended object, plan-level success per target.
Truth is used for evaluation only (the landing rule of grounding_stats.attribute_calls: own body within 30 mm, else nearest other body within 30 mm, else no body).
Usage: pilot/run.sh python scripts/grounding_loop_objects.py --text ../outputs/pilot/x_text_binned_frozen --point ../outputs/pilot/x_point2x_binned_frozen --out ../outputs/pilot/grounding_loop_objects.json"""
from __future__ import annotations
import argparse, collections, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.grounding_stats import GROSS_M, _landing_of  # noqa: E402

OBJECTS = ("alphabet_soup_1", "tomato_sauce_1", "butter_1", "cream_cheese_1", "ketchup_1", "orange_juice_1", "milk_1")


def _rows(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def _med(v, scale=1.0, nd=3):
    return None if not v else round(scale * float(np.median(v)), nd)


def _nearest_other(center, name, truth):
    c = np.asarray(center, float)[:2]
    d = {b: float(np.linalg.norm(c - np.asarray(p[0], float)[:2])) for b, p in truth.items() if b != name}
    near = min(d, key=d.get)
    return near if d[near] < GROSS_M else None


def one_run(run_dir: str) -> dict:
    per = {p["tag"]: p for p in _rows(os.path.join(run_dir, "perception.jsonl"))}
    calls = _rows(os.path.join(run_dir, "calls.jsonl")); learn = _rows(os.path.join(run_dir, "learning.jsonl")); plans = _rows(os.path.join(run_dir, "plans.jsonl"))
    T = collections.defaultdict(collections.Counter); conf = collections.defaultdict(collections.Counter); stages = collections.defaultdict(collections.Counter)
    succ_ok = collections.defaultdict(list); cat_stage = collections.defaultdict(collections.Counter); all_stage = collections.Counter(); unmatched = 0
    for c in calls:
        p = per.get(f"{c['layout_id']}-{c['k']}-est0") if c["call_index"] == 0 else per.get(c["call_id"])
        if p is None:
            unmatched += 1
            continue
        truth, est, tgt = c["pre_poses"], p["estimates"], c["obj"]
        e = est.get(tgt)
        cat = "failed" if (e is None or e.get("center") is None) else _landing_of(e["center"], tgt, truth)
        T[tgt]["n"] += 1; T[tgt][cat] += 1; T[tgt]["success"] += bool(c["success"])
        if cat == "other":
            conf[tgt][_nearest_other(e["center"], tgt, truth)] += 1
        if cat == "ok":
            succ_ok[tgt].append(bool(c["success"]))
        if c["success"]:
            continue
        stages[tgt][c["failure_stage"]] += 1; all_stage[c["failure_stage"]] += 1
        nb_bad = any((e2 is None or e2.get("center") is None or _landing_of(e2["center"], nm, truth) != "ok") for nm, e2 in est.items() if nm != tgt)
        cat_stage["target_wrong" if cat != "ok" else ("nb_wrong" if nb_bad else "all_right")][c["failure_stage"]] += 1
    G = collections.defaultdict(lambda: collections.defaultdict(list)); used = collections.defaultdict(collections.Counter); lat = []
    for p in per.values():
        for nm, e in p["estimates"].items():
            g = G[nm]; g["n"].append(1)
            if e is None or e.get("center") is None or e.get("err_xy") is None:
                g["failed"].append(1)
            else:
                en = float(np.linalg.norm(e["err_xy"]))
                if en < GROSS_M:                                   # on its own body: err_xy is the estimate's error against its own object
                    g["err"].append(en)
                    if e.get("err_raw_xy") is not None: g["err_raw"].append(float(np.linalg.norm(e["err_raw_xy"])))
                    if e.get("k_used") is not None: g["k_used"].append(float(e["k_used"]))
                    if e.get("k_true") is not None: g["k_true"].append(float(e["k_true"]))
                    mp = e.get("mask_px")
                    if isinstance(mp, dict): g["mask_px"].append(float(sum(v for v in mp.values() if v is not None)))
                else:
                    g["gross"].append(1)
            for cg in ((e or {}).get("grounding") or {}).values():
                used[nm][cg.get("used")] += 1
                if cg.get("latency_s") is not None: lat.append(float(cg["latency_s"]))
    L = collections.defaultdict(collections.Counter)
    for l in learn:
        if l.get("intended_object") is not None:
            L[l["obj"]]["n"] += 1; L[l["obj"]]["off"] += (not l["intended_object"])
    P = collections.defaultdict(collections.Counter)
    for pl in plans:
        t = pl["role_set"].split(":")[1]; P[t]["n"] += 1; P[t]["success"] += bool(pl["success"]); P[t][pl["plan"]] += bool(pl["success"])
    return {"n_calls": len(calls), "n_unmatched": unmatched, "failure_stages": dict(all_stage), "failure_stages_by_category": {k: dict(v) for k, v in cat_stage.items()},
            "targets": {o: {"n": v["n"], "success": round(v["success"] / v["n"], 3), "ok": v["ok"], "other": v["other"], "nowhere": v["nowhere"], "failed": v["failed"],
                            "success_given_ok": (round(float(np.mean(succ_ok[o])), 3) if succ_ok[o] else None), "stages": dict(stages[o]), "wrong_body": dict(conf[o])} for o, v in T.items()},
            "estimates": {o: {"n": len(g["n"]), "own_body": len(g["err"]), "gross": len(g["gross"]), "failed": len(g["failed"]), "err_mm": _med(g["err"], 1e3, 1), "err_raw_mm": _med(g["err_raw"], 1e3, 1),
                              "k_used": _med(g["k_used"]), "k_true": _med(g["k_true"]), "mask_px": _med(g["mask_px"], 1.0, 0)} for o, g in G.items()},
            "grounding_used": {o: dict(c) for o, c in used.items()}, "grounding_latency_mean_s": (round(float(np.mean(lat)), 3) if lat else None),
            "contacts_off_intended": {o: {"n": c["n"], "off": c["off"], "rate": round(c["off"] / c["n"], 3)} for o, c in L.items()},
            "plans_by_target": {o: {"n": c["n"], "success": round(c["success"] / c["n"], 3), "direct": c["direct"], "prep_o1": c["prep_o1"], "prep_o2": c["prep_o2"]} for o, c in P.items()}}


def render(out: dict) -> str:
    runs = list(out["runs"])
    L = ["# Stage-2 pair by object", ""]
    L += [f"Calls: " + ", ".join(f"{r} {out['runs'][r]['n_calls']} (unmatched {out['runs'][r]['n_unmatched']})" for r in runs), ""]
    for r in runs:
        L.append(f"Failure stages, {r}: {json.dumps(out['runs'][r]['failure_stages'])}; by category: {json.dumps(out['runs'][r]['failure_stages_by_category'])}")
    L += ["", "| target | run | calls | success | own body | wrong body | no body | failed est. | success given own body | failure stages | wrong body is |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for o in OBJECTS:
        for r in runs:
            t = out["runs"][r]["targets"].get(o)
            if t:
                L.append(f"| {o} | {r} | {t['n']} | {t['success']} | {t['ok']} | {t['other']} | {t['nowhere']} | {t['failed']} | {t['success_given_ok']} | {json.dumps(t['stages'])} | {json.dumps(t['wrong_body'])} |")
    L += ["", "| object | run | estimates | own body | gross | failed | error mm (own body) | raw error mm | k used | truth k | mask px (both cameras) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for o in OBJECTS:
        for r in runs:
            g = out["runs"][r]["estimates"].get(o)
            if g:
                L.append(f"| {o} | {r} | {g['n']} | {g['own_body']} | {g['gross']} | {g['failed']} | {g['err_mm']} | {g['err_raw_mm']} | {g['k_used']} | {g['k_true']} | {g['mask_px']} |")
    L.append("")
    for r in runs:
        L.append(f"Grounding used per camera, {r}: {json.dumps(out['runs'][r]['grounding_used'])}; mean grounding latency {out['runs'][r]['grounding_latency_mean_s']} s")
    L += ["", "| object | run | grasps with contact | off the intended object | rate |", "|---|---|---|---|---|"]
    for o in OBJECTS:
        for r in runs:
            c = out["runs"][r]["contacts_off_intended"].get(o)
            if c:
                L.append(f"| {o} | {r} | {c['n']} | {c['off']} | {c['rate']} |")
    L += ["", "| target | run | plans | success | direct | prep_o1 | prep_o2 |", "|---|---|---|---|---|---|---|"]
    for o in OBJECTS:
        for r in runs:
            p = out["runs"][r]["plans_by_target"].get(o)
            if p:
                L.append(f"| {o} | {r} | {p['n']} | {p['success']} | {p['direct']} | {p['prep_o1']} | {p['prep_o2']} |")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--text", required=True); ap.add_argument("--point", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for d in (a.text, a.point):
        for f in ("calls.jsonl", "plans.jsonl", "perception.jsonl", "learning.jsonl"):
            if not os.path.exists(os.path.join(d, f)):
                raise SystemExit(f"missing {os.path.join(d, f)}")
    out = {"runs": {"text": one_run(os.path.abspath(a.text)), "point": one_run(os.path.abspath(a.point))}, "dirs": {"text": os.path.abspath(a.text), "point": os.path.abspath(a.point)}}
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1, allow_nan=False)
    md = render(out)
    with open(os.path.splitext(a.out)[0] + ".md", "w") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    main()
