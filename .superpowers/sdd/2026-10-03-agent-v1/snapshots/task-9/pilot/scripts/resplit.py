"""Write a band-stratified parent split for a finished run from its layouts.json (geometry-only, seed-fixed).
Usage: pilot/run.sh python scripts/resplit.py --out ../outputs/pilot/transfer_v2 --seed 2026 [--name splits_stratified.json]"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.layouts import load, make_splits_stratified

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--split", default="24,8,16"); ap.add_argument("--name", default="splits_stratified.json"); a = ap.parse_args()
    lays = load(os.path.join(a.out, "layouts.json"))
    by_band = {}
    for l in lays:
        if l.role_set == "standard" and l.variant == "A":
            by_band.setdefault(l.band, []).append(l.parent_id)
    sizes = tuple(int(x) for x in a.split.split(","))
    sp = make_splits_stratified(by_band, sizes, seed=a.seed)
    sp["compositional"] = sorted({l.parent_id for l in lays if l.role_set == "swap"})
    json.dump(sp, open(os.path.join(a.out, a.name), "w"), indent=1)
    band_of = {l.parent_id: l.band for l in lays if l.variant == "A"}
    for k in ("train", "val", "test"):
        print(k, len(sp[k]), {b: sum(1 for p in sp[k] if band_of[p] == b) for b in ("blocked", "tight", "near", "free")})

if __name__ == "__main__": main()
