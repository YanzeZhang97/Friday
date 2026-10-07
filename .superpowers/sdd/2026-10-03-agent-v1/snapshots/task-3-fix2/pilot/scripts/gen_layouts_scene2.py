"""The cross-object layout set: 4 held-out targets x 6 parents (bands blocked/tight/near/free = 1/2/2/1) x variants A/B.
Usage: pilot/run.sh python scripts/gen_layouts_scene2.py --out ../outputs/pilot/transfer_scene2"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.layouts import generate_targets, load_specs, save, DEFAULT_GRIPPER, GripperGeom  # noqa: E402
from cap_pilot.scenecfg import SCENE2  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TARGETS = ["ketchup_1", "orange_juice_1", "milk_1", "butter_1"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--seed", type=int, default=2028)
    ap.add_argument("--bands", default="blocked=1,tight=2,near=2,free=1")
    ap.add_argument("--executor-json", default=os.path.join(HERE, "..", "..", "outputs", "pilot", "o_none_s0", "executor.json"))
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    g = GripperGeom(**json.load(open(a.executor_json))["gripper"]) if os.path.exists(a.executor_json) else DEFAULT_GRIPPER
    load_specs(SCENE2)
    bands = {kv.split("=")[0]: int(kv.split("=")[1]) for kv in a.bands.split(",")}
    lays = generate_targets(SCENE2, TARGETS, bands, a.seed, g)
    save(lays, os.path.join(a.out, "layouts.json"))
    json.dump({"all": sorted({l.parent_id for l in lays})}, open(os.path.join(a.out, "splits.json"), "w"), indent=1)
    by_band = {}
    for l in lays:
        by_band[l.band] = by_band.get(l.band, 0) + 1
    print(len(lays), "layouts; bands:", by_band)


if __name__ == "__main__":
    main()
