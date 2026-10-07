"""Statistics of check 3 (marked-candidate verification; measure_marked_verify.py): per scene and kind of home estimate, how often Molmo picks the
right candidate when it is marked and visible, abstains when it is absent, keeps a right estimate; the two-camera decision rules against the
observe subtask's adoption on the same rows; the yes/no verification of the current answer as a wrongness detector. Writes
outputs/pilot/marked_verify_report.{json,md}. Usage: pilot/run.sh python scripts/analyze_marked_verify.py [--run scene2=../outputs/pilot/marked_verify_scene2 ...]"""
from __future__ import annotations
import argparse, json, os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.perception_stats import cluster_bootstrap_mean  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot")
SCENES = ("scene1", "scene2")
CAMS = ("agentview", "robot0_eye_in_hand")
FORMS = ("which", "vocab")
KINDS = ("semantic", "lookalike", "nowhere", "own")


def load(path: str) -> list:
    with open(os.path.join(path, "marked.jsonl")) as f:
        return [r for r in (json.loads(l) for l in f if l.strip()) if not r.get("invalid")]


def _ci(values, groups, n_boot=500, seed=0) -> dict:
    v = np.asarray(values, float)
    if len(v) == 0:
        return {"point": None, "ci": [None, None], "n": 0}
    m, lo, hi = cluster_bootstrap_mean(v, np.asarray(groups), n_boot, seed)
    return {"point": float(m), "ci": [float(lo), float(hi)], "n": int(len(v))}


def _rate(mask_values) -> dict:
    v = [bool(x) for x in mask_values]
    return {"rate": (float(np.mean(v)) if v else None), "n": len(v)}


def own_visible(r: dict, cam: str) -> bool:
    """The right candidate is marked in this camera and not occluded there (agent-computable from the estimate and the depth image)."""
    own = [c["letter"] for c in r["candidates"] if c["landing"] == r["obj"]]
    pj = r["cams"].get(cam, {}).get("projection", {})
    return any(pj.get(L, {}).get("uv") is not None and not pj[L].get("occluded") for L in own)


def all_visible(r: dict, cam: str) -> bool:
    pj = r["cams"].get(cam, {}).get("projection", {})
    return bool(pj) and all(p.get("uv") is not None and not p.get("occluded") for p in pj.values())


def per_camera(rows: list) -> dict:
    """Per kind, camera and form: Molmo's pick on the marked image, split by whether the right candidate was there to pick."""
    out = {}
    for kind in KINDS:
        rk = [r for r in rows if r["kind"] == kind and r["n_cands"] >= 2]
        out[kind] = {"n_rows": len(rk), "own_in_cands": _rate(r["own_in_cands"] for r in rk), "cams": {}}
        for cam in CAMS:
            rc = [r for r in rk if r["cams"].get(cam, {}).get("which")]
            base = _rate(r["cams"][cam]["h_cam_landing"] == r["obj"] for r in rc)
            d = {"n": len(rc), "hybrid_own_this_cam": base, "own_visible": _rate(own_visible(r, cam) for r in rc), "forms": {}}
            for form in FORMS:
                a = [(r, r["cams"][cam][form]) for r in rc if r["cams"][cam].get(form)]
                vis = [(r, x) for r, x in a if own_visible(r, cam)]
                present = [(r, x) for r, x in a if r["own_in_cands"]]
                absent = [(r, x) for r, x in a if not r["own_in_cands"]]
                d["forms"][form] = {"pick_own_given_visible": _ci([x["verdict"] == "own" for _, x in vis], [r["parent_id"] for r, _ in vis]),
                                    "pick_own_given_present": _rate(x["verdict"] == "own" for _, x in present),
                                    "pick_other_given_visible": _rate(x["verdict"] in ("other", "nowhere") for _, x in vis),
                                    "none_given_absent": _rate(x["verdict"] == "none" for _, x in absent), "none_given_present": _rate(x["verdict"] == "none" for _, x in present),
                                    "unparsed": _rate(x["verdict"] == "unparsed" for _, x in a), "verdicts": {k: int(v) for k, v in pd.Series([x["verdict"] for _, x in a]).value_counts().items()}}
            out[kind]["cams"][cam] = d
    return out


def decide(r: dict, form: str, rule: str):
    """The agent's decision from the two cameras' answers (letters) without truth. 'agree': adopt the letter both cameras give; 'visible': use only
    the cameras in which every marked candidate is visible, adopt their common letter (one camera suffices); anything else, or any 'none', is 'ask'.
    Returns the adopted letter or None."""
    ans = {cam: (r["cams"].get(cam, {}).get(form) or {}).get("letter") for cam in CAMS}
    if rule == "agree" and any(L is None for L in ans.values()):      # a camera without a marked image (fewer than two candidates in view) cannot agree
        return None
    if rule == "visible":
        ans = {cam: L for cam, L in ans.items() if all_visible(r, cam)}
    letters = [L for L in ans.values() if L is not None and L not in ("none", "unparsed")]
    if not letters or len(letters) != len([L for L in ans.values() if L is not None]):
        return None
    return letters[0] if all(L == letters[0] for L in letters) else None


def decisions(rows: list) -> dict:
    """Per kind, form and rule: coverage (a letter adopted), precision (adopted letter is the right candidate), and the observe subtask's adoption
    precision on the same rows (rows it observed and resolved) for comparison."""
    out = {}
    for kind in KINDS:
        rk = [r for r in rows if r["kind"] == kind and r["n_cands"] >= 2 and any(r["cams"].get(c, {}).get("which") for c in CAMS)]
        obs = [r for r in rk if r["observe_adopted_own"] is not None]
        out[kind] = {"n_rows": len(rk), "observe_adoption_precision_same_rows": _ci([r["observe_adopted_own"] for r in obs], [r["parent_id"] for r in obs]), "rules": {}}
        for form in FORMS:
            for rule in ("agree", "visible"):
                dec = [(r, decide(r, form, rule)) for r in rk]
                adopted = [(r, L) for r, L in dec if L is not None]
                right = [next(c for c in r["candidates"] if c["letter"] == L)["landing"] == r["obj"] for r, L in adopted]
                out[kind]["rules"][f"{form}/{rule}"] = {"coverage": _rate(L is not None for _, L in dec), "precision": _ci(right, [r["parent_id"] for r, _ in adopted]),
                                                        "abstain_given_own_absent": _rate(L is None for r, L in dec if not r["own_in_cands"]),
                                                        "right_or_abstain": _rate((L is None) or (next(c for c in r["candidates"] if c["letter"] == L)["landing"] == r["obj"]) for r, L in dec)}
    return out


def yesno(rows: list) -> dict:
    """The verification question on the camera's own chosen candidate: P(yes | right), P(yes | wrong), per scene pooled over kinds, by kind, by camera."""
    recs = [(r, cam, r["cams"][cam]["yesno"]) for r in rows for cam in CAMS if r["cams"].get(cam, {}).get("yesno")]
    def split(sub):
        right = [x["answer"] for _, _, x in sub if x["target_right"]]; wrong = [x["answer"] for _, _, x in sub if not x["target_right"]]
        return {"n_right": len(right), "n_wrong": len(wrong), "yes_given_right": (float(np.mean([a == "yes" for a in right])) if right else None),
                "yes_given_wrong": (float(np.mean([a == "yes" for a in wrong])) if wrong else None),
                "no_given_wrong": (float(np.mean([a == "no" for a in wrong])) if wrong else None), "unparsed": float(np.mean([x["answer"] == "unparsed" for _, _, x in sub])) if sub else None}
    out = {"all": split(recs), "by_kind": {k: split([t for t in recs if t[0]["kind"] == k]) for k in KINDS}, "by_cam": {c: split([t for t in recs if t[1] == c]) for c in CAMS}}
    vis = [t for t in recs if (lambda r, cam, x: (r["cams"][cam]["projection"].get(x["letter"]) or {}).get("occluded") is False)(*t)]
    out["target_visible"] = split(vis)
    return out


def latency(rows: list) -> dict:
    lat = [x["latency_s"] for r in rows for cam in CAMS for f in (*FORMS, "yesno") for x in [r["cams"].get(cam, {}).get(f)] if x]
    return {"n_calls": len(lat), "median_s": (float(np.median(lat)) if lat else None), "p90_s": (float(np.percentile(lat, 90)) if lat else None)}


def fmt(x, nd=3):
    return "–" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{nd}f}"


def fr(d):
    return "–" if d is None or d.get("rate") is None else f"{d['rate']:.3f} (n={d['n']})"


def fci(c):
    return "–" if c is None or c.get("point") is None else f"{c['point']:.3f} [{c['ci'][0]:.3f}, {c['ci'][1]:.3f}] (n={c['n']})"


def render(rep: dict) -> str:
    L = ["# Marked-candidate verification: check 3 (exploratory, 2026-10-02)", "",
         "Rows: " + "; ".join(f"{s}: {rep[s]['n_rows']} ({json.dumps(rep[s]['kinds'])}, truth re-rendered within {rep[s]['max_truth_dev_mm']:.2f} mm)" for s in SCENES if s in rep) + ".",
         "Candidates = the doubt's single-view centres (both home cameras' chosen and text-top estimates, deduplicated within 3 cm), marked with lettered discs on the 2x home renders. "
         "'visible' = the candidate projects into the image and the depth there is within 3 cm of it (agent-computable). Truth enters only the landing of the picked candidate.", ""]
    for s in SCENES:
        if s not in rep:
            continue
        R = rep[s]
        L += [f"## {s}", "", f"Molmo calls {R['latency']['n_calls']}, median latency {fmt(R['latency']['median_s'], 2)} s (p90 {fmt(R['latency']['p90_s'], 2)} s).", "",
              "### Per camera and question form (rows with at least two marked candidates)", "",
              "| kind | rows | own among candidates | camera | hybrid own in this cam | own visible | form | pick own, own visible (CI) | pick own, own present | pick other, own visible | none, own absent | none, own present | unparsed |",
              "|---|" + "---|" * 12]
        for kind, d in R["per_camera"].items():
            for cam, c in d["cams"].items():
                for form, f in c["forms"].items():
                    L.append(f"| {kind} | {d['n_rows']} | {fr(d['own_in_cands'])} | {cam[:5]} | {fr(c['hybrid_own_this_cam'])} | {fr(c['own_visible'])} | {form} | {fci(f['pick_own_given_visible'])} | "
                             f"{fr(f['pick_own_given_present'])} | {fr(f['pick_other_given_visible'])} | {fr(f['none_given_absent'])} | {fr(f['none_given_present'])} | {fr(f['unparsed'])} |")
        L += ["", "### Two-camera decision rules against the observe subtask on the same rows", "",
              "agree = adopt the letter both cameras give (both must have a marked image); visible = use only the cameras in which every marked candidate is visible, one camera suffices; any 'none', disagreement or no usable camera = ask.", "",
              "| kind | rows | observe adoption precision (same rows) | rule | coverage | precision (CI) | right or abstain | abstain when own absent |", "|---|---|---|---|---|---|---|---|"]
        for kind, d in R["decisions"].items():
            for rule, v in d["rules"].items():
                L.append(f"| {kind} | {d['n_rows']} | {fci(d['observe_adoption_precision_same_rows'])} | {rule} | {fr(v['coverage'])} | {fci(v['precision'])} | {fr(v['right_or_abstain'])} | {fr(v['abstain_given_own_absent'])} |")
        y = R["yesno"]
        L += ["", "### Yes/no verification of the camera's own chosen candidate", "", "| subset | n right | n wrong | yes given right | yes given wrong | no given wrong | unparsed |", "|---|---|---|---|---|---|---|"]
        for name, v in (("all", y["all"]), ("target visible", y["target_visible"]), *((f"kind {k}", v) for k, v in y["by_kind"].items()), *((f"cam {c[:5]}", v) for c, v in y["by_cam"].items())):
            L.append(f"| {name} | {v['n_right']} | {v['n_wrong']} | {fmt(v['yes_given_right'])} | {fmt(v['yes_given_wrong'])} | {fmt(v['no_given_wrong'])} | {fmt(v['unparsed'])} |")
        L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--run", action="append", default=[], help="scene=path (default: ../outputs/pilot/marked_verify_<scene> for both scenes)")
    ap.add_argument("--out-name", default="marked_verify_report"); a = ap.parse_args()
    runs = dict(x.split("=", 1) for x in a.run) or {s: os.path.join(OUT, f"marked_verify_{s}") for s in SCENES}
    rep = {"generated": time.strftime("%Y-%m-%d %H:%M:%S")}
    for s, path in runs.items():
        if not os.path.exists(os.path.join(path, "marked.jsonl")):
            continue
        rows = load(path)
        rep[s] = {"path": os.path.abspath(path), "n_rows": len(rows), "kinds": {k: int(v) for k, v in pd.Series([r["kind"] for r in rows]).value_counts().items()},
                  "max_truth_dev_mm": float(max((r["truth_deviation_m"] for r in rows), default=0.0) * 1000), "per_camera": per_camera(rows), "decisions": decisions(rows), "yesno": yesno(rows), "latency": latency(rows)}
    json.dump(rep, open(os.path.join(OUT, a.out_name + ".json"), "w"), indent=1, allow_nan=False)
    open(os.path.join(OUT, a.out_name + ".md"), "w").write(render(rep))
    print(open(os.path.join(OUT, a.out_name + ".md")).read())


if __name__ == "__main__":
    main()
