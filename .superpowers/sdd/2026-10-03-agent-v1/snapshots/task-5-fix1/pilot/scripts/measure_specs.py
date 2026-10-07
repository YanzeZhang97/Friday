"""Measure object dimensions from the model of a scene and write the specs JSON the layout generator reads.
Usage: pilot/run.sh python scripts/measure_specs.py --scene scene2 --out cap_pilot/specs_scene2.json"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.scene import Scene  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402


def specs_of(scene) -> dict:
    return {n: {"half_xy": [float(o.half_xy[0]), float(o.half_xy[1])], "height": float(o.height), "rest_z": float(o.rest_z),
                "canonical_quat": [float(v) for v in o.canonical_quat], "mass": float(scene.model.body_mass[o.body_id])} for n, o in scene.objects.items()}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--scene", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    s = Scene(config=SCENES[a.scene])
    out = specs_of(s)
    s.close()
    json.dump(out, open(a.out, "w"), indent=1); print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
