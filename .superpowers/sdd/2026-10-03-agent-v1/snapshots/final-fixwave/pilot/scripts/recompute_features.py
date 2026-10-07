"""Recompute features.jsonl of a finished run from the logged pre-call poses with the current phi_cheap (e.g. after the
finger-height gating fix), and relabel layout bands with the current clearance proxy. The previous files are kept as
features_before_recompute.jsonl / band_relabel.json records the new bands.
Usage: pilot/run.sh python scripts/recompute_features.py --out ../outputs/pilot/transfer_v2"""
from __future__ import annotations
import argparse, json, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
import numpy as np  # noqa: E402
from cap_pilot.methods import load_run  # noqa: E402
from cap_pilot.layouts import load, GripperGeom, clearance_proxy, band_of, full_poses, P_CENTER  # noqa: E402
from cap_pilot.features import phi_cheap, phi_full, poses_to_triples  # noqa: E402


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); a = ap.parse_args()
    out = os.path.abspath(a.out)
    run = load_run(out)
    ex = run.executor
    g = GripperGeom(**ex["gripper"])
    canon = {n: np.array(o["canonical_quat"]) for n, o in ex["objects"].items()} if "canonical_quat" in next(iter(ex["objects"].values())) else None
    if canon is None:
        from cap_pilot.scene import Scene
        s = Scene(); canon = {n: o.canonical_quat.copy() for n, o in s.objects.items()}; s.close()
    base_xy = np.array([-0.51, 0.0])
    lays = {l.layout_id: l for l in load(os.path.join(out, "layouts.json"))}
    ridx = run.rollout_index()
    calls = run.calls
    src = os.path.join(out, "features.jsonl")
    if os.path.exists(src) and not os.path.exists(os.path.join(out, "features_before_recompute.jsonl")):
        shutil.copy(src, os.path.join(out, "features_before_recompute.jsonl"))
    rows = []
    for (lid, k), R in ridx.items():
        L = lays[lid]; T = L.target
        base = {"layout_id": lid, "parent_id": L.parent_id, "variant": L.variant, "role_set": L.role_set, "band": L.band, "clearance": L.clearance, "k": k}
        cd = calls[(calls.layout_id == lid) & (calls.k == k) & (calls.plan == "direct") & (calls.call_index == 0)]
        if cd.empty:
            continue
        pre = {n: (np.array(v[0]), np.array(v[1])) for n, v in cd.iloc[0]["pre_poses"].items()}
        tri0 = poses_to_triples(pre, canon)
        f = phi_cheap(tri0, T, "G", base_xy, g)
        rows.append({**base, "kind": "initial_direct", "obj": T, "dest": "G", "plan": "direct", "phi_cheap": f, "phi_full": phi_full(f, R["direct"]["initial"])})
        for j, plan in ((0, "prep_o1"), (1, "prep_o2")):
            O = L.neighbors[j]
            fp = phi_cheap(tri0, O, "P", base_xy, g)
            rows.append({**base, "kind": "initial_prep", "obj": O, "dest": "P", "plan": plan, "phi_cheap": fp, "phi_full": phi_full(fp, R[plan]["prep"])})
            tri_n = dict(tri0); tri_n[O] = (P_CENTER[0], P_CENTER[1], 0.0)
            fn = phi_cheap(tri_n, T, "G", base_xy, g)
            rows.append({**base, "kind": "nominal_target", "obj": T, "dest": "G", "plan": plan, "phi_cheap": fn, "phi_full": phi_full(fn, R[plan]["nominal_target"])})
            ca = calls[(calls.layout_id == lid) & (calls.k == k) & (calls.plan == plan) & (calls.call_index == 1)]
            if not ca.empty:
                pa = {n: (np.array(v[0]), np.array(v[1])) for n, v in ca.iloc[0]["pre_poses"].items()}
                fa = phi_cheap(poses_to_triples(pa, canon), T, "G", base_xy, g)
                rows.append({**base, "kind": "actual_target", "obj": T, "dest": "G", "plan": plan, "phi_cheap": fa, "phi_full": phi_full(fa, {})})
    with open(src, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    relabel, changed = {}, 0
    for lid, L in lays.items():
        c, _ = clearance_proxy(L.target, full_poses(L.poses), g)
        relabel[lid] = {"band": band_of(c), "clearance": float(c), "band_at_collection": L.band}
        changed += band_of(c) != L.band
    json.dump(relabel, open(os.path.join(out, "band_relabel.json"), "w"), indent=1)
    print(f"features recomputed: {len(rows)} rows; bands changed for {changed} of {len(lays)} layouts "
          f"(standard: {sum(1 for l in lays.values() if l.role_set == 'standard' and relabel[l.layout_id]['band'] != l.band)}, "
          f"swap: {sum(1 for l in lays.values() if l.role_set == 'swap' and relabel[l.layout_id]['band'] != l.band)})")


if __name__ == "__main__":
    main()
